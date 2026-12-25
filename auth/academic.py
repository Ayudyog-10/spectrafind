# auth/academic.py
# Dialog for a free academic project licence (university / research-institute e-mail addresses).
# Used from the licence screen (expired licence) and from the licence card in the sidebar.

import queue
import threading
import tkinter as tk

from config import license_config as cfg

BG = "#FFFFFF"
TEXT = "#0F172A"
MUTED = "#64748B"
GREEN = "#16A34A"
RED = "#DC2626"
FONT = "Segoe UI"
DURATIONS = (("1 month", 30), ("3 months", 91), ("6 months", 183))


def open_academic_dialog(root, client, on_granted):
    """Ask for institution, supervisor, project and duration; on success call on_granted(state, message)."""
    win = tk.Toplevel(root)
    win.title("Free academic licence")
    win.configure(bg=BG, padx=26, pady=22)
    win.resizable(False, False)
    win.transient(root)

    tk.Label(win, text="Free academic licence", bg=BG, fg=TEXT, font=(FONT, 16, "bold")).pack(anchor="w")
    tk.Label(win, text=("Free for teaching and non-commercial research, one project at a time. Reports are marked "
                        "\u201cAcademic licence \u2013 not for commercial use\u201d. For your next project, apply again "
                        "in the last 30 days of this one."),
             bg=BG, fg=MUTED, font=(FONT, 10), justify="left", wraplength=430).pack(anchor="w", pady=(4, 10))

    def field(label, width=48):
        tk.Label(win, text=label, bg=BG, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w", pady=(6, 2))
        var = tk.StringVar()
        tk.Entry(win, textvariable=var, font=(FONT, 11), width=width, relief="solid", bd=1, bg="white", fg=TEXT,
                 insertbackground=TEXT, highlightthickness=0).pack(anchor="w", ipady=3, fill=tk.X)
        return var

    inst = field("University or institute")
    sup = field("Supervisor or head of group")
    proj = field("Project title")
    tk.Label(win, text="Duration", bg=BG, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w", pady=(8, 2))
    days = tk.IntVar(value=DURATIONS[-1][1])
    row = tk.Frame(win, bg=BG)
    row.pack(anchor="w")
    for text, d in DURATIONS:
        tk.Radiobutton(row, text=text, variable=days, value=d, bg=BG, fg=TEXT, activebackground=BG,
                       selectcolor="white", font=(FONT, 10)).pack(side=tk.LEFT, padx=(0, 12))

    status = tk.Label(win, text="", bg=BG, fg=MUTED, font=(FONT, 10), justify="left", wraplength=430)
    buttons = tk.Frame(win, bg=BG)
    buttons.pack(anchor="w", pady=(14, 0))
    results = queue.Queue()

    def apply():
        if len(inst.get().strip()) < 2 or len(sup.get().strip()) < 2 or len(proj.get().strip()) < 5:
            status.config(text="Please fill in the institution, supervisor and project title.", fg=RED)
            return
        apply_btn.config(state="disabled")
        status.config(text="Requesting your academic licence\u2026", fg=MUTED)

        def work():
            try:
                results.put((client.request_academic(inst.get(), sup.get(), proj.get(), days.get()), None))
            except Exception as e:          # noqa: BLE001 - shown to the user
                results.put((None, e))
        threading.Thread(target=work, daemon=True).start()
        win.after(100, poll)

    def poll():
        try:
            result, error = results.get_nowait()
        except queue.Empty:
            if win.winfo_exists():
                win.after(100, poll)
            return
        if not win.winfo_exists():
            return
        apply_btn.config(state="normal")
        if error is not None:
            status.config(text=str(error), fg=RED)
            return
        state, message = result
        win.destroy()
        on_granted(state, message)

    apply_btn = tk.Button(buttons, text="Apply", command=apply, font=(FONT, 10, "bold"), padx=14)
    apply_btn.pack(side=tk.LEFT, padx=(0, 8))
    tk.Button(buttons, text="Cancel", command=win.destroy, font=(FONT, 10), padx=10).pack(side=tk.LEFT)
    status.pack(anchor="w", pady=(10, 0))
    tk.Label(win, text=f"Questions? Email {cfg.RENEWAL_EMAIL}", bg=BG, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(10, 0))
    win.grab_set()
    return win
