# Manual GUI smoke test of the AI assistant page. Usage: python tests/assistant_smoke.py <project root> <output folder>
"""The real app with a local fake OpenAI-compatible server standing in for the language model (no network, no key):
data dropped in -> assistant inspects, sets roles (approved on the card), builds two PLS models, saves the best,
writes the report, predicts SPC files from another instrument grid; one step rejected; audit chain verified."""
import json, os, sys, threading, time, subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(REPO)); os.chdir(OUT)
import matplotlib; matplotlib.use("Agg")
import tkinter as tk
from tkinter import messagebox
import pandas as pd

msgs = []
for name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, (lambda nm: lambda *a, **k: msgs.append((nm, a[0] if a else "", a[1] if len(a) > 1 else "")))(name))

from tests.test_agent import make_data
cal, new = make_data(str(OUT))

def tc(i, name, **args):
    return {"id": f"c{i}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
script = [
    ("Let me look at the data.", [tc(1, "list_datasets")]),
    ("Moisture % is the reference; Lot identifies the sample.", [tc(2, "set_data_roles", dataset="D1", reference_columns=["Moisture %"], sample_id_column="Lot")]),
    ("", [tc(3, "build_pls_model", dataset="D1"), tc(4, "build_pls_model", dataset="D1", preprocessing=[{"op": "snv"}, {"op": "savgol", "window": 11, "poly": 2}, {"op": "deriv1"}])]),
    ("", [tc(5, "compare_models")]),
    ("", [tc(6, "exclude_spectra", dataset="D1", spectra=["L03"], reason="Highest residual in M1")]),
    ("Saving M1 and predicting D2.", [tc(7, "save_model", model_id="M1", file_name="moisture"), tc(8, "write_model_report", model_id="M1"), tc(9, "predict", model="M1", dataset="D2")]),
    ("Done. M1 is saved with its report; D2 predictions are in the output folder.", []),
]
seen = []
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        text, calls = script.pop(0)
        msg = {"role": "assistant", "content": text or None}
        if calls:
            msg["tool_calls"] = calls
        data = json.dumps({"choices": [{"message": msg}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def log_message(self, *a): pass
srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()

import ui.app as uiapp
class Gate:
    def __init__(self, root, app): app.initialize_main_app()
uiapp.LicenceGate = Gate
root = tk.Tk(); root.geometry("1400x900+110+30")
app = uiapp.CalibrationApp(root); root.update()
app.show_page(app.tab_assistant); root.update()

app.a_provider.set("Other OpenAI-compatible"); app._a_preset()
app.a_url.set(f"http://127.0.0.1:{srv.server_port}/v1"); app.a_model.set("fake-model"); app.a_key.set("")
app.a_remember.set(False)
app._a_out = str(OUT / "assistant_out"); app._a_show_out()
import core.agent.providers as P
P.PRESETS["Other OpenAI-compatible"] = ("openai", "", "", False, "test")      # local fake server needs no key
app.a_who.set("Dr A. Analyst")

app._a_add([cal]); root.update()           # auto-starts the full analysis
app.a_auto.set(False); app._a_add([new])

decisions = []
t0 = time.time()
while (app._a_busy or app._a_pending) and time.time() - t0 < 180:
    root.update(); time.sleep(0.05)
    if app._a_pending is not None:
        summary = app.a_appr_sum.cget("text")
        ok = not summary.startswith("Exclude")
        if len(decisions) == 0:
            root.update(); time.sleep(0.3)
            if sys.platform == "darwin":
                x, y, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
                subprocess.run(["screencapture", "-x", "-R", f"{x},{y},{w},{h}", str(OUT / "assistant_approval.png")])
        decisions.append((summary, ok))
        if not ok:
            app.a_comment.set("Keep all lots; no assignable cause")
        app._a_decide(ok)
for _ in range(20):
    root.update(); time.sleep(0.05)
assert not app._a_busy, "assistant did not finish"
assert not [m for m in msgs if m[0] == "showerror"], msgs
text = app.a_chat.get("1.0", "end")
files = sorted(os.listdir(OUT / "assistant_out"))
assert "moisture.sfmodel" in files and any(f.endswith(".pdf") for f in files) and any(f.startswith("predictions_D2") for f in files), files
from core.agent.audit import AuditLog
ok, info = AuditLog(str(OUT / "assistant_out" / "audit.jsonl")).verify()
assert ok, info
assert [d[1] for d in decisions] == [True, False, True, True, True], decisions
assert max(len(json.dumps(r)) for r in seen) < 60000
if sys.platform == "darwin":
    x, y, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
    subprocess.run(["screencapture", "-x", "-R", f"{x},{y},{w},{h}", str(OUT / "assistant_done.png")])
print("approvals:", decisions)
print("files:", files)
print("audit:", info)
print("largest request to the model:", max(len(json.dumps(r)) for r in seen), "bytes")
print("chat tail:\n" + "\n".join(text.strip().splitlines()[-8:]))
root.destroy()
print("ASSISTANT SMOKE OK")
