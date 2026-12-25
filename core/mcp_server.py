"""SpectraFind as a Model Context Protocol (MCP) server, so Claude Desktop or another MCP client can drive it.

Start:   SpectraFind --mcp            (installed app)
         python main.py --mcp         (from source)
Options: --out DIR     folder for models, reports, predictions and the audit trail
                       (default ~/Documents/SpectraFind/MCP)
         --allow DIR   folder the client may read data from; repeat for several
                       (default: Documents, Desktop and Downloads)

The same tools as the built-in assistant (core/agent/tools.py), plus add_data and verify_audit_trail. Inputs are
validated with the same pydantic models; results are summaries (no spectra). Every call is written to the
hash-chained audit trail. The MCP client asks the user before each tool call; tools that write files are marked
as not read-only. A valid SpectraFind licence (trial or paid) on this computer is required.

Protocol: JSON-RPC 2.0, one message per line on stdin/stdout (MCP stdio transport). Nothing else is written to
stdout; logs go to stderr.
"""

import argparse
import json
import os
import sys
import traceback

from core.agent import tools as T
from core.agent.agent import _shrink
from core.agent.audit import AuditLog
from core.agent.workspace import Workspace, WorkspaceError
from core.readers import ReadError

SUPPORTED_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
ACTOR = "MCP client"


def _licence_ok():
    try:
        from auth.license_client import LicenceClient
        st = LicenceClient().state()
        if st.valid:
            from core import licence_tier
            licence_tier.set_tier(st.tier)
            return True, f"{st.status.lower()} {st.tier} licence, {st.days_left()} days left"
        return False, {"none": "not registered", "expired": "licence expired", "blocked": "licence blocked",
                       "clock": "computer clock was set back", "invalid": "licence file invalid"}.get(st.reason, st.reason)
    except Exception as e:                               # noqa: BLE001
        return False, f"licence could not be checked ({e})"


class Server:
    def __init__(self, out_dir, allowed, licence_check=_licence_ok, out=sys.stdout):
        self.ws = Workspace(out_dir)
        self.audit = AuditLog(os.path.join(out_dir, "audit.jsonl"))
        self.allowed = [os.path.realpath(os.path.expanduser(a)) for a in allowed]
        self.licence_check = licence_check
        self.out = out
        self.client = "unknown client"

    # ── tools ──
    def tool_list(self):
        items = [{"name": "add_data",
                  "description": "Read spectra (and reference values) from local files, folders or ZIPs in any format "
                                 "SpectraFind supports. Returns a summary of the new dataset (no spectra). Only folders "
                                 "the user allowed can be read: " + ", ".join(self.allowed),
                  "inputSchema": {"type": "object", "properties": {
                      "paths": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                                "description": "Absolute paths of files, folders or ZIP archives."},
                      "reference_table": {"type": "string",
                                          "description": "Optional table of reference values matched by sample or file name."}},
                      "required": ["paths"]},
                  "annotations": {"title": "Add data", "readOnlyHint": True, "openWorldHint": False}},
                 {"name": "verify_audit_trail", "description": "Check that the audit trail is complete and unaltered.",
                  "inputSchema": {"type": "object", "properties": {}},
                  "annotations": {"title": "Verify audit trail", "readOnlyHint": True, "openWorldHint": False}}]
        for s in T.schemas():
            needs = T.TOOLS[s["name"]][2]
            items.append({"name": s["name"], "description": s["description"].replace(
                " Requires the user's approval.", " Writes to the project or the output folder."),
                "inputSchema": s["parameters"],
                "annotations": {"title": s["name"].replace("_", " ").capitalize(), "readOnlyHint": not needs,
                                "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}})
        return items

    def _allowed(self, p):
        rp = os.path.realpath(os.path.expanduser(p))
        return any(rp == a or rp.startswith(a + os.sep) for a in self.allowed)

    def call(self, name, args):
        ok, info = self.licence_check()
        if not ok:
            return {"error": f"SpectraFind licence: {info}. Open SpectraFind to register or renew."}, True
        args = args or {}
        try:
            if name == "add_data":
                paths = args.get("paths") or []
                ref = args.get("reference_table")
                bad = [p for p in paths + ([ref] if ref else []) if not self._allowed(p)]
                if bad:
                    result = {"error": "Not in an allowed folder: " + ", ".join(bad) + ". Allowed: " + ", ".join(self.allowed)}
                elif missing := [p for p in paths + ([ref] if ref else []) if not os.path.exists(p)]:
                    result = {"error": "Not found: " + ", ".join(missing)}
                else:
                    dname, desc = self.ws.add_dataset(paths, references=ref)
                    result = desc
            elif name == "verify_audit_trail":
                ok_, msg = self.audit.verify()
                result = {"intact": ok_, "detail": msg, "file": self.audit.path}
            else:
                clean, err = T.validate(name, args)
                if err:
                    self.audit.record("mcp_rejected_invalid", {"tool": name, "args": args, "error": err}, actor=self._actor())
                    return {"error": err}, True
                result = T.TOOLS[name][1](self.ws, **clean)
                args = clean
        except (WorkspaceError, ReadError, ValueError) as e:
            result = {"error": str(e)}
        is_err = "error" in result
        self.audit.record("mcp_tool_run", {"tool": name, "args": args, "status": "error" if is_err else "ok",
                                           "result": _shrink(result)}, actor=self._actor())
        return _shrink(result), is_err

    def _actor(self):
        import getpass
        try:
            user = getpass.getuser()
        except Exception:                                # noqa: BLE001
            user = "unknown"
        return f"{user} via {self.client} (MCP)"

    # ── JSON-RPC ──
    def handle(self, msg):
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if method == "initialize":
            info = params.get("clientInfo") or {}
            self.client = f"{info.get('name', 'MCP client')} {info.get('version', '')}".strip()
            want = params.get("protocolVersion")
            ver = want if want in SUPPORTED_VERSIONS else SUPPORTED_VERSIONS[0]
            self.audit.record("mcp_session_start", {"client": self.client, "protocol": ver}, actor=self._actor())
            return self._ok(mid, {"protocolVersion": ver, "capabilities": {"tools": {"listChanged": False}},
                                  "serverInfo": {"name": "spectrafind", "title": "SpectraFind", "version": _version()},
                                  "instructions": "SpectraFind chemometrics. Never invent numbers: report only tool "
                                                  "results. Start with add_data, then list_datasets. Method validation "
                                                  "(ICH Q2(R2)) needs a protocol locked by a person in the SpectraFind app."})
        if method == "ping":
            return self._ok(mid, {})
        if method == "tools/list":
            return self._ok(mid, {"tools": self.tool_list()})
        if method == "tools/call":
            result, is_err = self.call(params.get("name"), params.get("arguments"))
            return self._ok(mid, {"content": [{"type": "text", "text": json.dumps(result, default=str, indent=1)}],
                                  "structuredContent": result if isinstance(result, dict) else {"result": result},
                                  "isError": is_err})
        if mid is None:                                  # notifications (initialized, cancelled …)
            return None
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}

    @staticmethod
    def _ok(mid, result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def serve(self, inp=sys.stdin):
        for line in inp:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                self._send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
                continue
            try:
                reply = self.handle(msg)
            except Exception as e:                       # noqa: BLE001
                traceback.print_exc(file=sys.stderr)
                reply = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": str(e)}}
            if reply is not None:
                self._send(reply)

    def _send(self, obj):
        self.out.write(json.dumps(obj, default=str) + "\n")
        self.out.flush()


def _version():
    try:
        from config.license_config import APP_VERSION
        return APP_VERSION
    except Exception:                                    # noqa: BLE001
        return "dev"


def main(argv=None):
    home = os.path.expanduser("~")
    p = argparse.ArgumentParser(prog="SpectraFind --mcp", description="SpectraFind MCP server (stdio)")
    p.add_argument("--mcp", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--out", default=os.path.join(home, "Documents", "SpectraFind", "MCP"))
    p.add_argument("--allow", action="append", default=None)
    a = p.parse_args(argv)
    allowed = a.allow or [os.path.join(home, d) for d in ("Documents", "Desktop", "Downloads")]
    real_stdout = sys.stdout
    sys.stdout = sys.stderr                              # stray prints from libraries must not corrupt the protocol
    Server(a.out, allowed, out=real_stdout).serve(sys.stdin)


if __name__ == "__main__":
    main()
