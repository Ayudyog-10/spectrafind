"""AI assistant page: bring data in (drop, files, folder, ZIP, Google Drive link), pick a language model with the
user's own key (or offline Ollama), and let the assistant run the analysis. Every step that changes the project or
writes a file stops on an approval card; everything is written to a hash-chained audit trail."""

import getpass
import json
import os
import queue
import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, simpledialog, ttk

from core import readers
from core.agent import intake, keys
from core.agent.agent import Agent
from core.agent.audit import AuditLog
from core.agent.providers import PRESETS, Provider, ProviderError
from core.agent.workspace import Workspace
from ui import theme as T

GOAL = ("Analyse the data I added: check it, choose the reference and sample-ID columns, compare sensible "
        "preprocessing options for PLS, pick the best model, save it with its PDF report, and predict any dataset "
        "that has no reference values. Ask me when something is ambiguous.")


def _card(parent, title):
    outer = tk.Frame(parent, bg=T.SURFACE, highlightthickness=1, highlightbackground=T.LINE)
    tk.Label(outer, text=title, bg=T.SURFACE, fg=T.INK, font=T.font(11, "bold")).pack(anchor="w", padx=16, pady=(12, 6))
    body = tk.Frame(outer, bg=T.SURFACE)
    body.pack(fill="both", expand=True, padx=16, pady=(0, 14))
    return outer, body


def _drop_frame_class():
    """A tk.Frame that accepts dropped files when tkdnd is available, else None."""
    try:
        from tkinterdnd2 import TkinterDnD
        return type("DropFrame", (tk.Frame, TkinterDnD.DnDWrapper), {})
    except Exception:                                    # noqa: BLE001
        return None


class AssistantMixin:
    def create_assistant_tab(self):
        f = self.tab_assistant
        self._a_q = queue.Queue()
        self._a_agent = None
        self._a_busy = False
        self._a_pending = None
        self._a_out = os.path.join(os.path.expanduser("~"), "Documents", "SpectraFind", "Assistant",
                                   datetime.now().strftime("%Y-%m-%d_%H%M"))
        self._a_ws = None
        self._a_audit = None

        wrap = tk.Frame(f, bg=T.BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)
        wrap.columnconfigure(0, weight=0, minsize=400)
        wrap.columnconfigure(1, weight=1)
        wrap.rowconfigure(0, weight=1)
        left = tk.Frame(wrap, bg=T.BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        right = tk.Frame(wrap, bg=T.BG)
        right.grid(row=0, column=1, sticky="nsew")

        # ── language model ──
        card, b = _card(left, "Language model")
        card.pack(fill="x")
        b.columnconfigure(1, weight=1)
        self.a_provider = tk.StringVar(value="Google Gemini")
        self.a_model = tk.StringVar()
        self.a_url = tk.StringVar()
        self.a_key = tk.StringVar()
        self.a_remember = tk.BooleanVar(value=True)
        rows = (("Provider", ttk.Combobox(b, textvariable=self.a_provider, values=list(PRESETS), state="readonly")),
                ("Model", ttk.Entry(b, textvariable=self.a_model)),
                ("Base URL", ttk.Entry(b, textvariable=self.a_url)),
                ("API key", ttk.Entry(b, textvariable=self.a_key, show="•")))
        for i, (lab, w) in enumerate(rows):
            tk.Label(b, text=lab, bg=T.SURFACE, fg=T.MUTE, font=T.font(9)).grid(row=i, column=0, sticky="w", pady=3)
            w.grid(row=i, column=1, sticky="ew", pady=3, padx=(10, 0))
        rows[0][1].bind("<<ComboboxSelected>>", lambda e: self._a_preset())
        tk.Checkbutton(b, text="Remember the key in the system keychain", variable=self.a_remember, bg=T.SURFACE,
                       fg=T.INK, activebackground=T.SURFACE, font=T.font(9)).grid(row=4, column=0, columnspan=2,
                                                                                 sticky="w", pady=(4, 0))
        self.a_note = tk.Label(b, text="", bg=T.SURFACE, fg=T.MUTE, font=T.font(8), wraplength=340, justify="left")
        self.a_note.grid(row=5, column=0, columnspan=2, sticky="w", pady=(2, 6))
        bt = tk.Frame(b, bg=T.SURFACE)
        bt.grid(row=6, column=0, columnspan=2, sticky="w")
        T.FlatButton(bt, text="Test connection", kind="secondary", command=self._a_test).pack(side="left")
        T.FlatButton(bt, text="Forget key", kind="secondary", command=self._a_forget).pack(side="left", padx=(8, 0))
        self._a_preset()

        # ── data ──
        card, b = _card(left, "Data")
        card.pack(fill="x", pady=(12, 0))
        Drop = _drop_frame_class()
        zone_cls = Drop or tk.Frame
        zone = zone_cls(b, bg=T.BRAND_TINT, highlightthickness=1, highlightbackground=T.BRAND_LINE, height=84)
        zone.pack(fill="x")
        zone.pack_propagate(False)
        dnd_ok = False
        if Drop is not None:
            try:
                from tkinterdnd2 import DND_FILES, TkinterDnD
                TkinterDnD._require(self.root)
                zone.drop_target_register(DND_FILES)
                zone.dnd_bind("<<Drop>>", lambda e: (self._a_add(list(self.root.tk.splitlist(e.data))), e.action)[1])
                dnd_ok = True
            except Exception:                            # noqa: BLE001
                dnd_ok = False
        tk.Label(zone, text="Drop files, folders or ZIPs here" if dnd_ok else "Add data with the buttons below",
                 bg=T.BRAND_TINT, fg=T.BRAND_TEXT, font=T.font(10, "bold")).pack(pady=(18, 0))
        tk.Label(zone, text="Instrument exports, JCAMP-DX, CSV/Excel, MATLAB" + ("" if dnd_ok else
                 " (drag-and-drop needs the tkinterdnd2 package)"), bg=T.BRAND_TINT, fg=T.MUTE, font=T.font(8)).pack()
        bt = tk.Frame(b, bg=T.SURFACE)
        bt.pack(fill="x", pady=(8, 0))
        for i, (txt, cmd) in enumerate((("Files / ZIP…", self._a_files), ("Folder…", self._a_folder),
                                        ("Drive link…", self._a_drive), ("Reference table…", self._a_refs))):
            T.FlatButton(bt, text=txt, kind="secondary", font=T.font(9), padx=8, pady=5, command=cmd).grid(
                row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0))
            bt.columnconfigure(i, weight=1)
        self.a_data = tk.Listbox(b, height=5, bg=T.SURFACE, fg=T.INK, font=T.font(9), relief="flat",
                                 highlightthickness=1, highlightbackground=T.LINE, activestyle="none")
        self.a_data.pack(fill="x", pady=(8, 0))
        self.a_auto = tk.BooleanVar(value=True)
        tk.Checkbutton(b, text="Start the analysis when data is added", variable=self.a_auto, bg=T.SURFACE,
                       fg=T.INK, activebackground=T.SURFACE, font=T.font(9)).pack(anchor="w", pady=(6, 0))
        of = tk.Frame(b, bg=T.SURFACE)
        of.pack(fill="x", pady=(4, 0))
        self.a_outlbl = tk.Label(of, text="", bg=T.SURFACE, fg=T.MUTE, font=T.font(8), wraplength=280, justify="left",
                                 anchor="w")
        self.a_outlbl.pack(side="left", fill="x", expand=True)
        T.FlatButton(of, text="Change…", kind="secondary", font=T.font(8), padx=6, pady=3,
                     command=self._a_change_out).pack(side="right")
        self._a_show_out()

        tk.Label(left, text="Privacy: the language model receives column names, counts, statistics and results only, "
                 "never spectra. With Ollama nothing leaves this computer. Every request, tool call and approval is "
                 "recorded in audit.jsonl in the output folder.", bg=T.BG, fg=T.MUTE, font=T.font(8), wraplength=390,
                 justify="left").pack(anchor="w", pady=(10, 0))

        # ── conversation ──
        conv, b = _card(right, "Conversation")
        conv.pack(fill="both", expand=True)
        tf = tk.Frame(b, bg=T.SURFACE)
        tf.pack(fill="both", expand=True)
        sb = ttk.Scrollbar(tf)
        sb.pack(side="right", fill="y")
        self.a_chat = tk.Text(tf, wrap="word", bg=T.SURFACE, fg=T.INK, font=T.font(10), relief="flat", padx=4,
                              pady=4, yscrollcommand=sb.set, highlightthickness=0, state="disabled")
        self.a_chat.pack(fill="both", expand=True)
        sb.config(command=self.a_chat.yview)
        self.a_chat.tag_configure("you", foreground=T.BRAND_TEXT, font=T.font(10, "bold"), spacing1=10)
        self.a_chat.tag_configure("youtext", foreground=T.INK, lmargin1=10, lmargin2=10, spacing3=6)
        self.a_chat.tag_configure("bot", foreground=T.INK, spacing1=4)
        self.a_chat.tag_configure("sys", foreground=T.MUTE, font=T.font(9), spacing1=4)
        self.a_chat.tag_configure("ok", foreground=T.OK, font=T.font(9, "bold"))
        self.a_chat.tag_configure("bad", foreground=T.BAD, font=T.font(9, "bold"))

        # approval card (hidden until needed)
        self.a_appr = tk.Frame(b, bg=T.WARN_TINT if hasattr(T, "WARN_TINT") else "#FFFBEB", highlightthickness=1,
                               highlightbackground=T.WARN)
        ab = self.a_appr.cget("bg")
        tk.Label(self.a_appr, text="APPROVAL NEEDED", bg=ab, fg=T.WARN, font=T.font(8, "bold")).pack(anchor="w", padx=14, pady=(10, 0))
        self.a_appr_sum = tk.Label(self.a_appr, text="", bg=ab, fg=T.INK, font=T.font(11, "bold"), wraplength=700,
                                   justify="left")
        self.a_appr_sum.pack(anchor="w", padx=14, pady=(2, 0))
        self.a_appr_args = tk.Label(self.a_appr, text="", bg=ab, fg=T.MUTE, font=T.font(8, mono=True), wraplength=700,
                                    justify="left")
        self.a_appr_args.pack(anchor="w", padx=14, pady=(2, 6))
        ar = tk.Frame(self.a_appr, bg=ab)
        ar.pack(fill="x", padx=14, pady=(0, 10))
        tk.Label(ar, text="Approved by", bg=ab, fg=T.MUTE, font=T.font(9)).pack(side="left")
        self.a_who = tk.StringVar(value=getpass.getuser())
        ttk.Entry(ar, textvariable=self.a_who, width=18).pack(side="left", padx=(6, 12))
        tk.Label(ar, text="Comment", bg=ab, fg=T.MUTE, font=T.font(9)).pack(side="left")
        self.a_comment = tk.StringVar()
        ttk.Entry(ar, textvariable=self.a_comment, width=24).pack(side="left", padx=(6, 12), fill="x", expand=True)
        br = tk.Frame(self.a_appr, bg=ab)
        br.pack(fill="x", padx=14, pady=(0, 12))
        T.FlatButton(br, text="Approve", kind="primary", command=lambda: self._a_decide(True)).pack(side="left")
        T.FlatButton(br, text="Reject", kind="danger", command=lambda: self._a_decide(False)).pack(side="left", padx=(8, 0))
        tk.Label(br, text="Your name and comment are recorded in the audit trail.", bg=ab, fg=T.MUTE,
                 font=T.font(8)).pack(side="left", padx=(12, 0))

        inp = tk.Frame(b, bg=T.SURFACE)
        inp.pack(fill="x", pady=(8, 0))
        self.a_input = ttk.Entry(inp)
        self.a_input.pack(side="left", fill="x", expand=True)
        self.a_input.bind("<Return>", lambda e: self._a_send())
        T.FlatButton(inp, text="Send", kind="primary", command=self._a_send).pack(side="left", padx=(8, 0))
        T.FlatButton(inp, text="Run full analysis", kind="secondary", command=lambda: self._a_send(GOAL)).pack(
            side="left", padx=(8, 0))
        T.FlatButton(inp, text="Stop", kind="secondary", command=self._a_stop).pack(side="left", padx=(8, 0))
        self._a_say("sys", "Add data on the left, choose a language model, then describe what you need (or press "
                           "Run full analysis). Free options: Gemini or Groq free tiers, OpenRouter free models, or "
                           "Ollama offline. Calculations always run in SpectraFind, not in the language model.")
        self.root.after(150, self._a_poll)

    # ───────── settings ─────────
    def _a_preset(self):
        kind, url, model, needs_key, note = PRESETS[self.a_provider.get()]
        self.a_url.set(url)
        self.a_model.set(model)
        self.a_key.set(keys.get(self.a_provider.get()) or "")
        self.a_note.configure(text=note + ("" if needs_key else " No key needed."))
        self._a_agent = None

    def _a_provider(self):
        key = self.a_key.get().strip() or None
        name = self.a_provider.get()
        if key:
            keys.put(name, key, remember=self.a_remember.get())
        return Provider(name, model=self.a_model.get().strip(), api_key=key, base_url=self.a_url.get().strip())

    def _a_test(self):
        try:
            p = self._a_provider()
            out = p.chat("Reply with the single word OK.", [{"role": "user", "content": "Connection test"}], [])
            messagebox.showinfo("Connection", f"{p.name} answered: {out['text'][:120] or '(no text)'}")
        except ProviderError as e:
            messagebox.showerror("Connection", str(e))

    def _a_forget(self):
        keys.forget(self.a_provider.get())
        self.a_key.set("")
        messagebox.showinfo("Key removed", f"The {self.a_provider.get()} key was removed from this computer.")

    def _a_show_out(self):
        self.a_outlbl.configure(text=f"Output folder: {self._a_out}")

    def _a_change_out(self):
        d = filedialog.askdirectory(title="Folder for models, reports, predictions and the audit trail")
        if d:
            self._a_out = d
            self._a_ws = self._a_audit = self._a_agent = None
            self._a_show_out()

    def _a_workspace(self):
        if self._a_ws is None:
            self._a_ws = Workspace(self._a_out)
            self._a_audit = AuditLog(os.path.join(self._a_out, "audit.jsonl"))
        return self._a_ws

    # ───────── data in ─────────
    def _a_files(self):
        paths = filedialog.askopenfilenames(title="Spectra and tables (any supported format, or ZIP)",
                                            filetypes=readers.FILETYPES)
        if paths:
            self._a_add(list(paths))

    def _a_folder(self):
        d = filedialog.askdirectory(title="Folder of spectra (a Google Drive for desktop folder works too)")
        if d:
            self._a_add([d])

    def _a_drive(self):
        link = simpledialog.askstring("Google Drive", "Paste the shared link of a file (or ZIP) in Google Drive.\n"
                                      "Sharing must be 'Anyone with the link'.", parent=self.root)
        if not link:
            return
        try:
            path = intake.download_drive_file(link)
        except intake.IntakeError as e:
            messagebox.showerror("Google Drive", str(e))
            return
        self._a_workspace()
        self._a_audit.record("drive_download", {"link": link, "saved_as": path})
        self._a_add([path])

    def _a_refs(self):
        ws = self._a_workspace()
        if not ws.datasets:
            messagebox.showinfo("Reference table", "Add the spectra first; the table is matched to them by sample or "
                                                   "file name.")
            return
        p = filedialog.askopenfilename(title="Reference values (one row per sample or file)",
                                       filetypes=[("Tables", "*.xlsx *.xls *.csv *.txt"), ("All files", "*.*")])
        if not p:
            return
        name = list(ws.datasets)[-1]
        try:
            readers.merge_references(ws.datasets[name], p)
        except Exception as e:                           # noqa: BLE001
            messagebox.showerror("Reference table", str(e))
            return
        self._a_audit.record("reference_table_added", {"dataset": name, "file": p})
        self._a_refresh_data()
        self._a_say("sys", f"Reference table added to {name}. {ws.datasets[name].notes[-1]}")

    def _a_add(self, paths):
        ws = self._a_workspace()
        try:
            name, desc = ws.add_dataset(paths)
        except Exception as e:                           # noqa: BLE001
            messagebox.showerror("Data not read", str(e))
            return
        self._a_audit.record("data_added", {"dataset": name, "paths": paths, "spectra": desc["spectra"],
                                            "points": desc["points"], "formats": desc["formats"]})
        self._a_refresh_data()
        ax = desc["x_axis"]
        self._a_say("sys", f"{name}: {desc['spectra']} spectra × {desc['points']} points"
                           + (f", {ax['from']}–{ax['to']} {ax['unit'] or ''}" if ax else "")
                           + f" from {desc['files']} file(s). Columns: "
                           + (", ".join(c["column"] for c in desc["columns"]) or "none"))
        if self.a_auto.get() and not self._a_busy:
            self._a_send(GOAL if len(ws.datasets) == 1 else f"I added dataset {name}. Continue with it.")

    def _a_refresh_data(self):
        self.a_data.delete(0, "end")
        for n, s in self._a_ws.datasets.items():
            ax = "" if s.axis is None else f" · {s.axis.min():.0f}–{s.axis.max():.0f} {s.unit or ''}"
            src = os.path.basename(s.sources[0]) + (f" +{len(set(s.sources)) - 1}" if len(set(s.sources)) > 1 else "")
            self.a_data.insert("end", f"{n} · {s.n} spectra · {s.X.shape[1]} pts{ax} · {src}")

    # ───────── conversation ─────────
    def _a_say(self, tag, text):
        self.a_chat.configure(state="normal")
        if tag == "you":
            self.a_chat.insert("end", "You\n", "you")
            self.a_chat.insert("end", text.strip() + "\n", "youtext")
        else:
            prefix = {"ok": "✓ ", "bad": "✗ "}.get(tag, "")
            self.a_chat.insert("end", prefix + text.strip() + "\n", tag)
        self.a_chat.configure(state="disabled")
        self.a_chat.see("end")

    def _a_send(self, text=None):
        text = (text or self.a_input.get()).strip()
        if not text:
            return
        if self._a_busy:
            messagebox.showinfo("Assistant", "The assistant is still working. Wait, or press Stop.")
            return
        ws = self._a_workspace()
        try:
            if self._a_agent is None:
                old = getattr(self, "_a_history", [])
                self._a_agent = Agent(self._a_provider(), ws, self._a_audit, self._a_approve_blocking,
                                      lambda k, d: self._a_q.put(("event", k, d)))
                self._a_agent.messages = old
                self._a_history = old
        except ProviderError as e:
            messagebox.showerror("Language model", str(e))
            return
        self.a_input.delete(0, "end")
        self._a_say("you", text)
        self._a_busy = True
        self._a_agent.stopped = False

        def work():
            try:
                final = self._a_agent.send(text)
                self._a_q.put(("done", final, None))
            except Exception as e:                       # noqa: BLE001
                self._a_q.put(("event", "error", f"{type(e).__name__}: {e}"))
                self._a_q.put(("done", "", None))
        threading.Thread(target=work, daemon=True).start()

    def _a_stop(self):
        if self._a_agent is not None:
            self._a_agent.stopped = True
        if self._a_pending is not None:
            self._a_decide(False, "stopped by the user")

    def _a_approve_blocking(self, step):
        """Called from the worker thread: waits for the person's decision on the approval card."""
        ev = threading.Event()
        box = {}
        self._a_q.put(("approve", step, (ev, box)))
        ev.wait()
        return box["ok"], box["who"], box["comment"]

    def _a_decide(self, ok, comment=None):
        if self._a_pending is None:
            return
        who = self.a_who.get().strip()
        if ok and not who:
            messagebox.showwarning("Approval", "Enter the name of the person approving this step.")
            return
        ev, box = self._a_pending
        box.update(ok=ok, who=who or "unknown", comment=comment if comment is not None else self.a_comment.get().strip())
        self._a_pending = None
        self.a_comment.set("")
        self.a_appr.pack_forget()
        ev.set()

    def _a_poll(self):
        try:
            while True:
                kind, a, b = self._a_q.get_nowait()
                if kind == "approve":
                    self._a_pending = b
                    self.a_appr_sum.configure(text=a["summary"])
                    self.a_appr_args.configure(text=json.dumps(a["args"], ensure_ascii=False)[:600])
                    self.a_appr.pack(fill="x", pady=(8, 0), before=self.a_input.master)
                    self.root.bell()
                elif kind == "done":
                    self._a_busy = False
                elif a == "assistant":
                    self._a_say("bot", b)
                elif a == "running":
                    self._a_say("sys", f"Running: {b['summary']}")
                elif a == "result":
                    if b["status"] == "ok":
                        self._a_say("ok", _result_line(b["step"]["tool"], b["result"]))
                    else:
                        self._a_say("bad", b["result"].get("error", "failed"))
                elif a == "rejected":
                    self._a_say("bad", f"Not approved: {b['summary']}")
                elif a == "invalid":
                    self._a_say("sys", f"Refused invalid step ({b[:160]})")
                elif a == "error":
                    self._a_say("bad", b)
                elif a == "approval":
                    pass
        except queue.Empty:
            pass
        self.root.after(150, self._a_poll)


def _result_line(tool, r):
    if tool == "build_pls_model":
        t, cv = r["test"][0], r["cross_validation"][0]
        return (f"{r['model']}: {r['preprocessing']}, {r['components']} components, RMSECV {cv.get('rmsep')}, "
                f"RMSEP {t.get('rmsep')}, R² test {t.get('r2')}; {r['outside_model_95pct']['count']} spectra outside the model")
    if tool == "save_model":
        return f"Saved {r['saved']}"
    if tool == "write_model_report":
        return f"Report written: {r['report']}"
    if tool == "predict":
        return (f"Predicted {r['spectra']} spectra → {r['file']} ({r['outside_model']['count']} outside the model). "
                f"{r['alignment']}")
    if tool == "set_data_roles":
        return f"Reference values: {', '.join(r['references'])}" + (f"; sample ID: {r['sample_id']}" if r.get("sample_id") else "")
    if tool == "compare_models":
        return "Compared: " + "; ".join(f"{m['model']} RMSECV {m['RMSECV']}" for m in r["models"])
    if tool == "list_datasets":
        return f"Looked at {len(r['datasets'])} dataset(s)"
    if tool == "exclude_spectra":
        return f"Excluded {r['excluded_now']} spectra"
    return f"{tool} done"
