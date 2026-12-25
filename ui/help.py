# ui/help.py
# ═══════════════════════════════════════════════════════════════
# HelpMixin: the Help centre page (user manual, FAQs, search, help options) and context help (F1 / ? button).
# Content lives in core/help_content.py, shared with the PDF manual.
# ═══════════════════════════════════════════════════════════════

import json
import os
import platform
import queue
import subprocess
import sys
import threading
import tkinter as tk
import urllib.parse
import urllib.request
import webbrowser
from tkinter import filedialog, messagebox, ttk

from config import license_config as cfg
from config.settings import get_asset_path
from core import help_content as H
from ui import theme as T

FAQ_ID = "__faq__"


def _open_path(path):
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", path])
        elif sys.platform == "win32":
            os.startfile(path)                           # noqa: S606
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:                                    # noqa: BLE001
        pass


def _read_text_asset(name):
    for p in (get_asset_path(name), os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), name)):
        try:
            with open(p, encoding="utf-8") as f:
                return f.read()
        except OSError:
            continue
    return f"{name} is missing from this installation."


def _version_tuple(v):
    out = []
    for part in str(v).lstrip("vV").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out + [0] * (3 - len(out)))


class HelpMixin:
    # ------------------------------------------------------------------ page
    def create_help_tab(self):
        f = self.tab_help
        wrap = tk.Frame(f, bg=T.BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)
        wrap.columnconfigure(0, minsize=290)
        wrap.columnconfigure(1, weight=1)
        wrap.rowconfigure(1, weight=1)

        # help options strip
        opts = tk.Frame(wrap, bg=T.BG)
        opts.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        for i, (text, kind, cmd) in enumerate((("Contact support…", "primary", self.help_contact),
                                ("Copy diagnostics", "secondary", self.help_copy_diagnostics),
                                ("Download manual (PDF)…", "secondary", self.help_save_manual_pdf),
                                ("Check for updates", "secondary", self.help_check_updates),
                                ("Copy Claude Desktop setup", "secondary", self.help_copy_mcp_config),
                                ("Licence agreement", "secondary", lambda: self.help_show_text("End user licence agreement", "EULA.txt")),
                                ("Third-party notices", "secondary", lambda: self.help_show_text("Third-party software notices", "NOTICE")),
                                ("About", "secondary", self.help_about))):
            T.FlatButton(opts, text=text, kind=kind, command=cmd, padx=12, pady=5).grid(
                row=i // 4, column=i % 4, sticky="ew", padx=(0, 8), pady=(0, 6))
            opts.columnconfigure(i % 4, weight=1, uniform="opt")

        # left: search + contents
        left = tk.Frame(wrap, bg=T.SURFACE, highlightthickness=1, highlightbackground=T.LINE)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        tk.Label(left, text="SEARCH", bg=T.SURFACE, fg=T.MUTE, font=T.font(8, "bold")).pack(anchor="w", padx=14, pady=(12, 4))
        self.help_query = tk.StringVar()
        self.help_entry = ttk.Entry(left, textvariable=self.help_query)
        self.help_entry.pack(fill="x", padx=14)
        self.help_query.trace_add("write", lambda *a: self._help_search_changed())
        tk.Label(left, text="CONTENTS", bg=T.SURFACE, fg=T.MUTE, font=T.font(8, "bold")).pack(anchor="w", padx=14, pady=(14, 4))
        tree_frame = tk.Frame(left, bg=T.SURFACE)
        tree_frame.pack(fill="both", expand=True, padx=8, pady=(0, 10))
        self.help_tree = ttk.Treeview(tree_frame, show="tree", selectmode="browse")
        sb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.help_tree.yview)
        self.help_tree.configure(yscrollcommand=sb.set)
        self.help_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        groups = {}
        for s in H.MANUAL:
            g = groups.get(s["group"])
            if g is None:
                g = groups[s["group"]] = self.help_tree.insert("", "end", text=s["group"], open=True)
            self.help_tree.insert(g, "end", iid=s["id"], text=s["title"])
        self.help_tree.insert("", "end", iid=FAQ_ID, text="Frequently asked questions")
        self.help_tree.bind("<<TreeviewSelect>>", self._help_tree_selected)

        # right: reader
        right = tk.Frame(wrap, bg=T.SURFACE, highlightthickness=1, highlightbackground=T.LINE)
        right.grid(row=1, column=1, sticky="nsew")
        self.help_text = tk.Text(right, wrap="word", bg=T.SURFACE, fg=T.INK, relief="flat", padx=28, pady=22,
                                 font=T.font(10), cursor="arrow", highlightthickness=0, spacing2=2)
        rsb = ttk.Scrollbar(right, orient="vertical", command=self.help_text.yview)
        self.help_text.configure(yscrollcommand=rsb.set)
        self.help_text.pack(side="left", fill="both", expand=True)
        rsb.pack(side="right", fill="y")
        t = self.help_text
        t.tag_configure("eyebrow", foreground=T.MUTE, font=T.font(8, "bold"), spacing1=2)
        t.tag_configure("title", foreground=T.INK, font=T.font(18, "bold"), spacing1=4, spacing3=10)
        t.tag_configure("h", foreground=T.INK, font=T.font(11, "bold"), spacing1=12, spacing3=4)
        t.tag_configure("p", foreground=T.INK, spacing3=8)
        t.tag_configure("li", foreground=T.INK, lmargin1=10, lmargin2=30, spacing3=4)
        t.tag_configure("tip", foreground=T.INK, background=T.BRAND_TINT, lmargin1=10, lmargin2=10, rmargin=10,
                        spacing1=6, spacing3=8)
        t.tag_configure("warn", foreground=T.INK, background=T.WARN_TINT, lmargin1=10, lmargin2=10, rmargin=10,
                        spacing1=6, spacing3=8)
        t.tag_configure("label", font=T.font(10, "bold"))
        t.tag_configure("th", foreground=T.MUTE, font=T.font(9, "bold"), spacing1=6, spacing3=3)
        t.tag_configure("td", foreground=T.INK, spacing3=3)
        t.tag_configure("q", foreground=T.INK, font=T.font(10, "bold"), spacing1=10, spacing3=2)
        t.tag_configure("a", foreground=T.INK, lmargin1=0, spacing3=4)
        t.tag_configure("cat", foreground=T.BRAND_TEXT, font=T.font(9, "bold"), spacing1=14)
        t.tag_configure("muted", foreground=T.MUTE)
        t.tag_configure("link", foreground=T.BRAND_TEXT, underline=True)
        t.tag_bind("link", "<Enter>", lambda e: t.configure(cursor="hand2"))
        t.tag_bind("link", "<Leave>", lambda e: t.configure(cursor="arrow"))
        t.bind("<Key>", lambda e: None if (e.state & 0x4 or e.state & 0x8) and e.keysym.lower() in ("c", "a") else "break")
        for w in (f, wrap, t, self.help_tree, self.help_entry):
            w.bind("<Control-f>", self._help_focus_search)
            w.bind("<Command-f>", self._help_focus_search)
        self._help_links = 0
        self.root.bind_all("<F1>", lambda e: self.open_context_help())
        self.help_show("welcome")

    # ------------------------------------------------------------------ navigation
    def open_context_help(self):
        """Help for the page on screen (F1 and the header's Help button)."""
        cur = self._current() if hasattr(self, "_current") else None
        section = "welcome"
        if cur is not None:
            for attr, val in vars(self).items():
                if val is cur["frame"]:
                    section = H.page_section(attr) or section
                    break
        self.show_page(self.tab_help)
        self.help_show(section)

    def _help_focus_search(self, event=None):
        self.help_entry.focus_set()
        self.help_entry.select_range(0, "end")
        return "break"

    def _help_tree_selected(self, event=None):
        sel = self.help_tree.selection()
        if not sel:
            return
        iid = sel[0]
        if iid == FAQ_ID:
            self._help_render_faq()
        elif any(s["id"] == iid for s in H.MANUAL):
            self._help_render_section(iid)

    def help_show(self, section_id):
        if self.help_tree.exists(section_id):
            if self.help_tree.selection() != (section_id,):
                self.help_tree.selection_set(section_id)       # triggers the render
            else:
                self._help_tree_selected()
            self.help_tree.see(section_id)

    # ------------------------------------------------------------------ rendering
    def _help_begin(self):
        t = self.help_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        for tag in t.tag_names():
            if tag.startswith("lk"):
                t.tag_delete(tag)
        return t

    def _help_link(self, text, command, base=("p",)):
        self._help_links += 1
        tag = f"lk{self._help_links}"
        self.help_text.insert("end", text, (*base, "link", tag))
        self.help_text.tag_bind(tag, "<Button-1>", lambda e: command())

    def _help_render_section(self, sid):
        s = next(x for x in H.MANUAL if x["id"] == sid)
        t = self._help_begin()
        t.insert("end", s["group"].upper() + "\n", "eyebrow")
        t.insert("end", s["title"] + "\n", "title")
        for kind, val in s["body"]:
            if kind == "p":
                t.insert("end", val + "\n", "p")
            elif kind == "h":
                t.insert("end", val + "\n", "h")
            elif kind == "steps":
                for i, v in enumerate(val, 1):
                    t.insert("end", f"{i}.\t{v}\n", "li")
                t.insert("end", "\n", "p")
            elif kind == "bullets":
                for v in val:
                    t.insert("end", f"•\t{v}\n", "li")
                t.insert("end", "\n", "p")
            elif kind in ("tip", "warn"):
                t.insert("end", ("Tip  " if kind == "tip" else "Important  "), (kind, "label"))
                t.insert("end", val + "\n", kind)
            elif kind == "table":
                w = max(len(r[0]) for r in val)
                stop = min(max(150, int(w * 7.2) + 30), 330)
                tag = f"lkt{id(val)}"
                t.tag_configure(tag, tabs=(stop,), lmargin2=stop)
                t.insert("end", "\t".join(val[0]) + "\n", ("th", tag))
                for r in val[1:]:
                    t.insert("end", "\t".join(r) + "\n", ("td", tag))
                t.insert("end", "\n", "p")
        t.tag_configure("li", tabs=(30,))
        # previous / next
        ids = [x["id"] for x in H.MANUAL]
        i = ids.index(sid)
        t.insert("end", "\n", "p")
        if i > 0:
            self._help_link("← " + H.MANUAL[i - 1]["title"], lambda j=ids[i - 1]: self.help_show(j))
            t.insert("end", "      ", "p")
        if i < len(ids) - 1:
            self._help_link(H.MANUAL[i + 1]["title"] + " →", lambda j=ids[i + 1]: self.help_show(j))
        else:
            self._help_link("Frequently asked questions →", lambda: self.help_show(FAQ_ID))
        if s["page"] and hasattr(self, s["page"]):
            t.insert("end", "\n\n", "p")
            self._help_link("Go to this page", lambda p=s["page"]: self.show_page(getattr(self, p)))
        t.insert("end", "\n", "p")
        t.configure(state="disabled")
        t.yview_moveto(0)

    def _help_render_faq(self):
        t = self._help_begin()
        t.insert("end", "REFERENCE\n", "eyebrow")
        t.insert("end", "Frequently asked questions\n", "title")
        cat = None
        for c, q, a in H.FAQ:
            if c != cat:
                cat = c
                t.insert("end", c.upper() + "\n", "cat")
            t.insert("end", q + "\n", "q")
            t.insert("end", a + "\n", "a")
        t.insert("end", "\nDidn't find an answer? ", ("p", "muted"))
        self._help_link("Contact support", self.help_contact)
        t.insert("end", "\n", "p")
        t.configure(state="disabled")
        t.yview_moveto(0)

    def _help_search_changed(self):
        q = self.help_query.get().strip()
        if not q:
            self.help_show("welcome")
            return
        hits = H.search(q)
        t = self._help_begin()
        t.insert("end", "SEARCH\n", "eyebrow")
        t.insert("end", f"{len(hits)} result{'s' if len(hits) != 1 else ''} for “{q}”\n", "title")
        if not hits:
            t.insert("end", "Try fewer or different words, or browse the contents on the left.\n", ("p", "muted"))
        for score, kind, ref, title, snip in hits:
            if kind == "manual":
                self._help_link(title, lambda r=ref: self.help_show(r), base=("q",))
            else:
                self._help_link(title, lambda r=ref: self._help_open_faq(r), base=("q",))
                t.insert("end", "   FAQ", ("q", "muted"))
            t.insert("end", "\n" + snip + "\n", ("a", "muted"))
        t.configure(state="disabled")

    def _help_open_faq(self, n):
        self.help_show(FAQ_ID)
        q = H.FAQ[n][1]
        idx = self.help_text.search(q, "1.0", "end")
        if idx:
            self.help_text.see(idx)
            self.help_text.tag_remove("sel", "1.0", "end")
            self.help_text.tag_add("sel", idx, f"{idx} lineend")

    # ------------------------------------------------------------------ help options
    def help_diagnostics(self):
        st = getattr(self, "licence_state", None)
        lic = "not checked" if st is None else (f"{st.status or '-'} ({st.tier}), {st.days_left()} days left" if st.valid
                                                 else f"not valid ({st.reason})")
        return "\n".join([
            f"SpectraFind {cfg.APP_VERSION}" + (" (installed)" if getattr(sys, "frozen", False) else " (source)"),
            f"System: {platform.system()} {platform.release()} ({platform.machine()})",
            f"Python: {platform.python_version()}  Tk: {self.root.tk.call('info', 'patchlevel')}",
            f"Licence: {lic}",
            f"Appearance: {getattr(T, 'MODE', 'light')}",
        ])

    def help_copy_diagnostics(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.help_diagnostics())
        messagebox.showinfo("Diagnostics copied", "Version and system details are on the clipboard (no data, no "
                                                  "e-mail address):\n\n" + self.help_diagnostics())

    def help_contact(self):
        win = tk.Toplevel(self.root)
        win.title("Contact SpectraFind support")
        win.configure(bg=T.SURFACE)
        win.transient(self.root)
        win.resizable(False, False)
        body = tk.Frame(win, bg=T.SURFACE)
        body.pack(fill="both", expand=True, padx=24, pady=20)
        tk.Label(body, text="Contact support", bg=T.SURFACE, fg=T.INK, font=T.font(14, "bold")).pack(anchor="w")
        tk.Label(body, text="This opens a new e-mail in your mail program. Nothing is sent until you press Send there.",
                 bg=T.SURFACE, fg=T.MUTE, font=T.font(9), wraplength=420, justify="left").pack(anchor="w", pady=(2, 12))
        row = tk.Frame(body, bg=T.SURFACE)
        row.pack(fill="x")
        tk.Label(row, text="Topic", bg=T.SURFACE, fg=T.INK, font=T.font(10)).pack(side="left")
        topic = tk.StringVar(value=H.SUPPORT_TOPICS[0])
        ttk.Combobox(row, textvariable=topic, values=H.SUPPORT_TOPICS, state="readonly", width=26).pack(side="left", padx=(10, 0))
        diag = tk.BooleanVar(value=True)
        ttk.Checkbutton(body, text="Include diagnostics (version and system; no data)", variable=diag).pack(anchor="w", pady=(12, 0))
        addr = cfg.RENEWAL_EMAIL
        arow = tk.Frame(body, bg=T.RAISED)
        arow.pack(fill="x", pady=(14, 0))
        tk.Label(arow, text=f"Support address:  {addr}", bg=T.RAISED, fg=T.INK, font=T.font(10)).pack(side="left", padx=10, pady=8)

        def copy_addr():
            self.root.clipboard_clear()
            self.root.clipboard_append(addr)

        T.FlatButton(arow, text="Copy", kind="secondary", command=copy_addr, padx=10, pady=3).pack(side="right", padx=8)

        def send():
            text = "Please describe the problem or question here.\n\n"
            if diag.get():
                text += "----\n" + self.help_diagnostics() + "\n"
            url = "mailto:" + addr + "?" + urllib.parse.urlencode(
                {"subject": f"SpectraFind {cfg.APP_VERSION} support: {topic.get()}", "body": text},
                quote_via=urllib.parse.quote)
            webbrowser.open(url)
            win.destroy()

        btns = tk.Frame(body, bg=T.SURFACE)
        btns.pack(fill="x", pady=(16, 0))
        T.FlatButton(btns, text="Open e-mail", kind="primary", command=send, padx=14, pady=6).pack(side="right")
        T.FlatButton(btns, text="Cancel", kind="secondary", command=win.destroy, padx=14, pady=6).pack(side="right", padx=8)
        win.grab_set()

    def help_save_manual_pdf(self):
        path = filedialog.asksaveasfilename(title="Save the user manual", defaultextension=".pdf",
                                            initialfile=f"SpectraFind-{cfg.APP_VERSION}-User-Manual.pdf",
                                            filetypes=[("PDF", "*.pdf")])
        if not path:
            return
        try:
            H.build_pdf(path)
        except Exception as e:                           # noqa: BLE001
            messagebox.showerror("Manual", f"The manual could not be written:\n{e}")
            return
        _open_path(path)

    def help_check_updates(self, silent=False):
        """Ask GitHub for the latest release in a worker thread; the answer is picked up on the Tk thread."""
        box = queue.Queue()

        def work():
            try:
                req = urllib.request.Request("https://api.github.com/repos/Ayudyog-10/spectrafind/releases/latest",
                                             headers={"Accept": "application/vnd.github+json",
                                                      "User-Agent": f"SpectraFind/{cfg.APP_VERSION}"})
                with urllib.request.urlopen(req, timeout=8) as r:
                    box.put((json.loads(r.read().decode("utf-8")).get("tag_name", ""), None))
            except Exception as e:                       # noqa: BLE001
                box.put((None, e))

        def poll(tries=0):
            try:
                tag, err = box.get_nowait()
            except queue.Empty:
                if tries < 60:
                    self.root.after(200, lambda: poll(tries + 1))
                return
            self._help_update_result(tag, err, silent)

        threading.Thread(target=work, daemon=True).start()
        self.root.after(200, poll)

    def _help_update_result(self, tag, err, silent):
        if err is not None or not tag:
            if not silent:
                msg = "No release has been published yet." if "404" in str(err) else f"Could not check for updates ({err})."
                messagebox.showinfo("Check for updates", msg)
            return
        if _version_tuple(tag) > _version_tuple(cfg.APP_VERSION):
            if messagebox.askyesno("Update available", f"SpectraFind {tag.lstrip('v')} is available (you have "
                                   f"{cfg.APP_VERSION}). Open the download page?"):
                webbrowser.open(H.PRODUCT_URL)
        elif not silent:
            messagebox.showinfo("Check for updates", f"You have the latest version ({cfg.APP_VERSION}).")

    def help_mcp_config(self):
        if getattr(sys, "frozen", False):
            entry = {"command": sys.executable, "args": ["--mcp"]}
        else:
            main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
            entry = {"command": sys.executable, "args": [main, "--mcp"]}
        return json.dumps({"mcpServers": {"spectrafind": entry}}, indent=2)

    def help_copy_mcp_config(self):
        cfg_text = self.help_mcp_config()
        self.root.clipboard_clear()
        self.root.clipboard_append(cfg_text)
        messagebox.showinfo("Claude Desktop setup", "Copied to the clipboard. In Claude Desktop open Settings → "
                            "Developer → Edit Config, paste it into claude_desktop_config.json (merge with any "
                            "servers already there), save, and restart Claude Desktop.\n\n" + cfg_text)

    def help_show_text(self, title, asset):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry("760x620")
        win.configure(bg=T.SURFACE)
        win.transient(self.root)
        frame = tk.Frame(win, bg=T.SURFACE)
        frame.pack(fill="both", expand=True, padx=16, pady=16)
        txt = tk.Text(frame, wrap="word", bg=T.SURFACE, fg=T.INK, relief="flat", font=T.font(9, mono=True),
                      padx=10, pady=10, highlightthickness=1, highlightbackground=T.LINE)
        sb = ttk.Scrollbar(frame, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        txt.insert("1.0", _read_text_asset(asset))
        txt.configure(state="disabled")
        T.FlatButton(win, text="Close", kind="secondary", command=win.destroy, padx=14, pady=6).pack(anchor="e", padx=16, pady=(0, 14))

    def help_about(self):
        messagebox.showinfo("About SpectraFind",
                            f"SpectraFind™ {cfg.APP_VERSION}\nChemometrics & calibration\n\n{cfg.TRADEMARK}\n{cfg.COPYRIGHT}\n\n"
                            "Use is subject to the end user licence agreement (Help → Licence agreement). Open-source "
                            "components are listed under Help → Third-party notices.\n\n" + H.PRODUCT_URL)
