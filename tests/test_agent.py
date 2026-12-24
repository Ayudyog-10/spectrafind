"""Assistant: audit chain, typed tool validation, the approve/execute loop with a scripted model, and the exact
request formats of both provider kinds against local fake servers (no network, no API keys)."""

import io
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import pandas as pd

from core.agent import intake, tools
from core.agent.agent import Agent
from core.agent.audit import AuditLog
from core.agent.providers import Provider, ProviderError
from core.agent.workspace import Workspace
from tests.test_readers import spc_bytes

AX = np.linspace(1000, 1700, 120)


def spectra(conc, rng):
    x = (AX - AX.min()) / np.ptp(AX)
    base = rng.uniform(0.4, 0.8, len(conc))
    return (conc[:, None] * 0.05 * np.exp(-((x - 0.4) / 0.07) ** 2) + base[:, None] * (1 + 0.3 * x)
            + rng.normal(0, 0.002, (len(conc), len(AX))))


def make_data(d):
    rng = np.random.default_rng(3)
    conc = np.repeat(rng.uniform(1, 10, 30), 2)
    df = pd.DataFrame(spectra(conc, rng), columns=[f"{a:.2f}" for a in AX])
    df.insert(0, "Moisture %", conc.round(3))
    df.insert(0, "Lot", np.repeat([f"L{i:02d}" for i in range(30)], 2))
    df.to_csv(os.path.join(d, "cal.csv"), index=False)
    new = os.path.join(d, "new")
    os.makedirs(new)
    grid = np.linspace(990, 1710, 200)
    for i, row in enumerate(spectra(np.array([2.0, 5.0, 8.0]), rng)):
        open(os.path.join(new, f"N{i}.spc"), "wb").write(spc_bytes([np.interp(grid, AX, row)], grid[0], grid[-1]))
    return os.path.join(d, "cal.csv"), new


class Scripted:
    """Stands in for a language model: returns prepared replies and keeps what it was sent."""
    name, model = "scripted", "test"

    def __init__(self, replies):
        self.replies, self.seen = list(replies), []

    def chat(self, system, messages, tools_):
        self.seen.append(json.loads(json.dumps(messages, default=str)))
        return self.replies.pop(0)


def call(i, name, **args):
    return {"id": f"c{i}", "name": name, "args": args}


class AuditTest(unittest.TestCase):
    def test_chain_and_tamper(self):
        p = os.path.join(tempfile.mkdtemp(), "audit.jsonl")
        a = AuditLog(p)
        for i in range(3):
            a.record("e", {"i": i})
        self.assertEqual(a.verify(), (True, "3 records, chain intact"))
        AuditLog(p).record("reopened")
        lines = open(p).read().splitlines()
        lines[1] = lines[1].replace('"i":1', '"i":9')
        open(p, "w").write("\n".join(lines) + "\n")
        self.assertIn("altered", a.verify()[1])
        open(p, "w").write("\n".join([lines[0]] + lines[2:]) + "\n")
        self.assertFalse(a.verify()[0])
        with self.assertRaises(ValueError):
            AuditLog(p)


class ToolValidationTest(unittest.TestCase):
    def test_concurrent_writers(self):
        d = tempfile.mkdtemp()
        log = AuditLog(os.path.join(d, "a.jsonl"))
        ts = [threading.Thread(target=lambda i=i: [log.record("e", {"t": i, "n": n}) for n in range(50)]) for i in range(8)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        ok, msg = log.verify()
        self.assertTrue(ok, msg)
        self.assertEqual(log._seq, 400)

    def test_typed_inputs(self):
        ok, err = tools.validate("build_pls_model", {"dataset": "D1", "preprocessing": [{"op": "savgol", "window": 10, "poly": 2}]})
        self.assertIsNone(ok)
        self.assertIn("odd", err)
        _, err = tools.validate("build_pls_model", {"dataset": "D1", "max_components": "many"})
        self.assertIn("max_components", err)
        _, err = tools.validate("build_pls_model", {"dataset": "D1", "preprocessing": [{"op": "savgol", "window": 5, "poly": 5}]})
        self.assertIn("poly", err)
        _, err = tools.validate("lock_protocol", {})
        self.assertIn("Unknown tool", err)
        a, err = tools.validate("build_pls_model", {"dataset": "D1", "preprocessing": [{"op": "snv"}]})
        self.assertIsNone(err)
        self.assertEqual(a["split"], "kennard_stone")
        names = {s["name"] for s in tools.schemas()}
        self.assertFalse(any("lock" in n or "sign" in n for n in names))


class AgentLoopTest(unittest.TestCase):
    def test_full_workflow_with_approvals(self):
        d = tempfile.mkdtemp()
        cal, new = make_data(d)
        ws = Workspace(os.path.join(d, "out"))
        ws.add_dataset([cal])
        ws.add_dataset([new])
        audit = AuditLog(os.path.join(d, "out", "audit.jsonl"))
        model = Scripted([
            {"text": "Looking at the data.", "tool_calls": [call(1, "list_datasets")]},
            {"text": "", "tool_calls": [call(2, "set_data_roles", dataset="D1", reference_columns=["Moisture %"],
                                             sample_id_column="Lot")]},
            {"text": "", "tool_calls": [call(3, "build_pls_model", dataset="D1", preprocessing=[{"op": "savgol", "window": 8, "poly": 2}])]},
            {"text": "", "tool_calls": [call(4, "build_pls_model", dataset="D1"),
                                        call(5, "build_pls_model", dataset="D1", preprocessing=[{"op": "snv"}])]},
            {"text": "", "tool_calls": [call(6, "compare_models")]},
            {"text": "", "tool_calls": [call(7, "exclude_spectra", dataset="D1", spectra=["L00"], reason="looks odd to me")]},
            {"text": "", "tool_calls": [call(8, "save_model", model_id="M1", file_name="moisture pls"),
                                        call(9, "write_model_report", model_id="M1"),
                                        call(10, "predict", model="M1", dataset="D2")]},
            {"text": "Done: model M1 saved, report written, 3 new spectra predicted.", "tool_calls": []}])
        approvals = []

        def approve(step):
            approvals.append(step["tool"])
            return (step["tool"] != "exclude_spectra"), "Dr Analyst", "" if step["tool"] != "exclude_spectra" else "no reason"
        events = []
        ag = Agent(model, ws, audit, approve, lambda k, v: events.append(k))
        final = ag.send("Build a moisture calibration and predict the new spectra.")
        self.assertTrue(final.startswith("Done"))
        self.assertEqual(approvals, ["set_data_roles", "exclude_spectra", "save_model", "write_model_report", "predict"])
        self.assertIn("invalid", events)                    # the even window was refused before running
        self.assertEqual(len(ws.candidates), 2)
        files = os.listdir(os.path.join(d, "out"))
        self.assertIn("moisture pls.sfmodel", files)
        self.assertTrue(any(f.endswith(".pdf") for f in files) and any(f.startswith("predictions_D2") for f in files))
        pred = pd.read_excel(os.path.join(d, "out", [f for f in files if f.startswith("predictions_D2")][0]))
        self.assertTrue(np.allclose(pred.filter(like="Predicted").values.ravel(), [2, 5, 8], atol=0.6), pred)
        self.assertEqual(ws.roles["D1"]["excluded"], {})     # rejected step did not run
        ok, msg = audit.verify()
        self.assertTrue(ok, msg)
        recs = [json.loads(l) for l in open(os.path.join(d, "out", "audit.jsonl"))]
        appr = [r for r in recs if r["event"] == "approval"]
        self.assertEqual([r["details"]["approved"] for r in appr], [True, False, True, True, True])
        self.assertTrue(all(r["actor"] == "Dr Analyst" for r in appr))
        # the model never received spectra: no list in any message longer than the cap, no raw value dumps
        def longest(o):
            if isinstance(o, dict):
                return max([longest(v) for v in o.values()] + [0])
            if isinstance(o, list):
                return max([len(o)] + [longest(v) for v in o])
            if isinstance(o, str) and o.startswith("{"):
                try:
                    return longest(json.loads(o))
                except json.JSONDecodeError:
                    return 0
            return 0
        self.assertLessEqual(max(longest(m) for m in model.seen[-1]), 41)
        self.assertLess(sum(len(json.dumps(m)) for m in model.seen[-1]), 60000)


class _Fake(BaseHTTPRequestHandler):
    replies, requests = [], []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
        status, payload = type(self).replies.pop(0)
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class ProviderFormatTest(unittest.TestCase):
    def serve(self, replies):
        _Fake.replies, _Fake.requests = list(replies), []
        srv = HTTPServer(("127.0.0.1", 0), _Fake)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_port}/v1"

    def convo(self):
        return [{"role": "user", "content": "hi"},
                {"role": "assistant", "content": "checking", "tool_calls": [{"id": "t1", "name": "list_datasets", "args": {}}]},
                {"role": "tool", "id": "t1", "name": "list_datasets", "content": "{\"datasets\": []}"}]

    def test_openai_compatible(self):
        url = self.serve([(200, {"choices": [{"message": {"content": None, "tool_calls": [
            {"id": "x1", "type": "function", "function": {"name": "compare_models", "arguments": "{}"}}]}}]}),
            (429, {"error": "slow down"})])
        p = Provider("Other OpenAI-compatible", model="m", api_key="k-test", base_url=url)
        out = p.chat("sys", self.convo(), tools.schemas())
        self.assertEqual(out["tool_calls"], [{"id": "x1", "name": "compare_models", "args": {}}])
        req = _Fake.requests[0]
        self.assertEqual(req["path"], "/v1/chat/completions")
        self.assertEqual(req["headers"]["authorization"], "Bearer k-test")
        roles = [m["role"] for m in req["body"]["messages"]]
        self.assertEqual(roles, ["system", "user", "assistant", "tool"])
        self.assertEqual(req["body"]["messages"][3]["tool_call_id"], "t1")
        self.assertEqual(req["body"]["tools"][0]["type"], "function")
        with self.assertRaisesRegex(ProviderError, "Rate limit"):
            p.chat("sys", self.convo(), tools.schemas())

    def test_anthropic(self):
        url = self.serve([(200, {"content": [{"type": "text", "text": "ok"},
                                             {"type": "tool_use", "id": "u1", "name": "list_datasets", "input": {}}]})])
        p = Provider("Anthropic (Claude)", model="claude-test", api_key="k-test", base_url=url)
        out = p.chat("sys", self.convo(), tools.schemas())
        self.assertEqual(out, {"text": "ok", "tool_calls": [{"id": "u1", "name": "list_datasets", "args": {}}]})
        req = _Fake.requests[0]
        self.assertEqual(req["path"], "/v1/messages")
        self.assertEqual(req["headers"]["x-api-key"], "k-test")
        msgs = req["body"]["messages"]
        self.assertEqual([m["role"] for m in msgs], ["user", "assistant", "user"])
        self.assertEqual(msgs[2]["content"][0]["type"], "tool_result")
        self.assertIn("input_schema", req["body"]["tools"][0])

    def test_key_required(self):
        with self.assertRaisesRegex(ProviderError, "API key"):
            Provider("Groq")
        Provider("Ollama (offline, this computer)")      # no key needed


class IntakeTest(unittest.TestCase):
    def test_drive_links(self):
        self.assertEqual(intake.drive_file_id("https://drive.google.com/file/d/1AbCdEfGhIjKlMn/view?usp=sharing"),
                         "1AbCdEfGhIjKlMn")
        self.assertEqual(intake.drive_file_id("https://drive.google.com/open?id=1AbCdEfGhIjKlMn"), "1AbCdEfGhIjKlMn")
        with self.assertRaisesRegex(intake.IntakeError, "folder"):
            intake.drive_file_id("https://drive.google.com/drive/folders/1AbCdEfGhIjKlMn")

        class R(io.BytesIO):
            headers = {"Content-Type": "application/zip", "Content-Disposition": 'attachment; filename="../batch.zip"'}
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
        d = tempfile.mkdtemp()
        p = intake.download_drive_file("https://drive.google.com/file/d/1AbCdEfGhIjKlMn/view", d,
                                       opener=lambda req, timeout: R(b"PK data"))
        self.assertEqual(os.path.dirname(p), d)                # "../" cannot escape the folder

        class H(R):
            headers = {"Content-Type": "text/html"}
        with self.assertRaisesRegex(intake.IntakeError, "Anyone with"):
            intake.download_drive_file("https://drive.google.com/file/d/1AbCdEfGhIjKlMn/view", d,
                                       opener=lambda req, timeout: H(b"<html>"))


if __name__ == "__main__":
    unittest.main()
