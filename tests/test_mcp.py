"""MCP server: protocol handshake, tool listing, a full workflow over JSON-RPC, folder allow-list, licence gate,
audit trail, and the real `main.py --mcp` process over stdio."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

from core.agent.audit import AuditLog
from core.mcp_server import Server
from tests.test_agent import make_data

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rpc(server, method, params=None, mid=1):
    return server.handle({"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}})


def tool(server, name, **args):
    r = rpc(server, "tools/call", {"name": name, "arguments": args})["result"]
    return r["structuredContent"], r["isError"]


class TestMCPServer(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.cal, self.new = make_data(self.d)
        self.out = os.path.join(self.d, "out")
        self.s = Server(self.out, [self.d], licence_check=lambda: (True, "test"), out=io.StringIO())

    def test_handshake_and_listing(self):
        r = rpc(self.s, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                        "clientInfo": {"name": "claude-ai", "version": "1.0"}})["result"]
        self.assertEqual(r["protocolVersion"], "2025-06-18")
        self.assertEqual(r["serverInfo"]["name"], "spectrafind")
        self.assertIn("tools", r["capabilities"])
        self.assertEqual(rpc(self.s, "initialize", {"protocolVersion": "1999-01-01"})["result"]["protocolVersion"],
                         "2025-06-18")
        self.assertIsNone(self.s.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        tools = {t["name"]: t for t in rpc(self.s, "tools/list")["result"]["tools"]}
        for name in ("add_data", "list_datasets", "build_pls_model", "save_model", "predict", "verify_audit_trail"):
            self.assertIn(name, tools)
            self.assertEqual(tools[name]["inputSchema"]["type"], "object")
        self.assertTrue(tools["list_datasets"]["annotations"]["readOnlyHint"])
        self.assertFalse(tools["save_model"]["annotations"]["readOnlyHint"])
        self.assertEqual(rpc(self.s, "no/such")["error"]["code"], -32601)

    def test_workflow(self):
        rpc(self.s, "initialize", {"clientInfo": {"name": "claude-ai"}})
        d1, err = tool(self.s, "add_data", paths=[self.cal])
        self.assertFalse(err, d1)
        self.assertEqual(d1["spectra"], 60)
        _, err = tool(self.s, "add_data", paths=[self.new])
        self.assertFalse(err)
        _, err = tool(self.s, "set_data_roles", dataset="D1", reference_columns=["Moisture %"], sample_id_column="Lot")
        self.assertFalse(err)
        bad, err = tool(self.s, "build_pls_model", dataset="D1", preprocessing=[{"op": "savgol", "window": 8}])
        self.assertTrue(err)
        self.assertIn("odd", bad["error"])
        m, err = tool(self.s, "build_pls_model", dataset="D1", preprocessing=[{"op": "snv"}])
        self.assertFalse(err, m)
        mid = m["model"]
        saved, err = tool(self.s, "save_model", model_id=mid, file_name="moisture")
        self.assertFalse(err, saved)
        self.assertTrue(os.path.exists(os.path.join(saved["folder"], saved["saved"])))
        pred, err = tool(self.s, "predict", model=mid, dataset="D2")
        self.assertFalse(err, pred)
        audit, err = tool(self.s, "verify_audit_trail")
        self.assertTrue(audit["intact"])
        ok, _ = AuditLog(os.path.join(self.out, "audit.jsonl")).verify()
        self.assertTrue(ok)
        with open(os.path.join(self.out, "audit.jsonl")) as f:
            recs = [json.loads(x) for x in f if x.strip()]
        self.assertTrue(any("claude-ai" in r.get("actor", "") for r in recs))
        # no spectra in what goes back to the client
        self.assertLess(len(json.dumps(m)), 20000)

    def test_allow_list_and_licence(self):
        outside = tempfile.mkdtemp()
        r, err = tool(self.s, "add_data", paths=[os.path.join(outside, "x.csv")])
        self.assertTrue(err)
        self.assertIn("allowed folder", r["error"])
        r, err = tool(self.s, "add_data", paths=[os.path.join(self.d, "..", os.path.basename(outside), "x.csv")])
        self.assertTrue(err)
        locked = Server(self.out, [self.d], licence_check=lambda: (False, "licence expired"), out=io.StringIO())
        r, err = tool(locked, "list_datasets")
        self.assertTrue(err)
        self.assertIn("expired", r["error"])

    def test_stdio_process(self):
        env = dict(os.environ, SPECTRAFIND_LICENSE_DIR=tempfile.mkdtemp())
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "list_datasets", "arguments": {}}}]
        p = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), "--mcp", "--out",
                            os.path.join(self.d, "o2"), "--allow", self.d],
                           input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True,
                           timeout=180, cwd=ROOT, env=env)
        lines = [json.loads(x) for x in p.stdout.splitlines() if x.strip()]
        self.assertEqual([x["id"] for x in lines], [1, 2, 3], p.stderr[-2000:])
        self.assertEqual(lines[0]["result"]["serverInfo"]["name"], "spectrafind")
        # unregistered computer: tools refuse with a licence message
        self.assertTrue(lines[2]["result"]["isError"])
        self.assertIn("licence", lines[2]["result"]["content"][0]["text"].lower())


if __name__ == "__main__":
    unittest.main()
