# auth/license_window.py
# ═══════════════════════════════════════════════════════════════════════
# LicenceGate: the screen shown before the main app.
#
#   valid licence on this computer  -> open the app at once (works offline), check in quietly
#   no licence                      -> register: name, organisation, Gmail or academic e-mail -> code -> 30-day trial
#   academic address                -> free academic licence per project (auth/academic.py)
#   expired / blocked               -> request renewal from info@metaspeq.com, or check again
# ═══════════════════════════════════════════════════════════════════════

import gc
import os
import queue
import threading
import tkinter as tk
import urllib.parse
import webbrowser
from tkinter import messagebox

from auth.academic import open_academic_dialog
from auth.agreement import AgreementMixin
from auth.license_client import LicenceClient, LicenceState, ServerRefused, ServerUnavailable
from config import license_config as cfg
from config.constants import ICO_NAME
from config.settings import get_asset_path
from core import licence_tier

BG = "#F8FAFC"
CARD = "#FFFFFF"
TEXT = "#0F172A"
MUTED = "#64748B"
BLUE = "#2563EB"
GREEN = "#16A34A"
RED = "#DC2626"
FONT = "Segoe UI"


class LicenceGate(AgreementMixin):
    def __init__(self, root, app, client: LicenceClient | None = None):
        self.root = root
        self.app = app
        self.client = client or LicenceClient()
        app.licence_gate = self      # the sidebar licence card needs it before this constructor returns
        self._results = queue.Queue()
        self.frame = None
        self.app_started = False

        _close_splash()
        self._set_icon()
        self.root.after(50, self._poll)

        state = self.client.state()
        if state.valid:
            self._start_app(state)
            self._run(self.client.checkin, self._after_background_checkin, quiet=True)
        elif state.reason == "none":
            self._show_register()
        else:
            self._show_blocked(state)
            # A renewal may already be in the sheet: check straight away.
            self._run(self.client.checkin, self._after_checkin, quiet=True)

    # ───────────────────────── background work ─────────────────────────

    def _run(self, fn, on_done, *args, quiet=False):
        """Run fn(*args) off the UI thread; on_done(result, error) runs back on the UI thread.

        The worker thread only sees fn (a LicenceClient method), its args and the result queue. It must
        never hold a reference to a Tk object: if the last reference to one is dropped on a non-UI
        thread, Tcl aborts the process ("async handler deleted by the wrong thread").
        """
        self._job_seq = getattr(self, "_job_seq", 0) + 1
        job = self._job_seq
        self._pending = getattr(self, "_pending", {})
        self._pending[job] = (on_done, quiet)
        results = self._results

        def work():
            try:
                results.put((job, fn(*args), None))
            except Exception as e:   # noqa: BLE001 - every error is shown to the user
                results.put((job, None, e))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        try:
            while True:
                job, result, error = self._results.get_nowait()
                on_done, quiet = self._pending.pop(job)
                if error is not None and not quiet and not isinstance(error, (ServerRefused, ServerUnavailable)):
                    messagebox.showerror("Licence", f"Unexpected error: {error}")
                on_done(result, error)
        except queue.Empty:
            pass
        try:
            self.root.after(100, self._poll)
        except tk.TclError:
            pass   # window closed

    # ───────────────────────── screens ─────────────────────────

    def _new_card(self, title, subtitle=""):
        self._drop_frame()
        self.frame = tk.Frame(self.root, bg=BG)
        self.frame.pack(fill=tk.BOTH, expand=True)
        card = tk.Frame(self.frame, bg=CARD, padx=36, pady=30, highlightbackground="#E2E8F0", highlightthickness=1)
        card.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(card, text="SpectraFind™", bg=CARD, fg=BLUE, font=(FONT, 11, "bold")).pack(anchor="w")
        tk.Label(self.frame, text=f"{cfg.TRADEMARK}   {cfg.COPYRIGHT}", bg=BG, fg=MUTED, font=(FONT, 8)).place(
            relx=0.5, rely=1.0, anchor="s", y=-12)
        tk.Label(card, text=title, bg=CARD, fg=TEXT, font=(FONT, 20, "bold")).pack(anchor="w", pady=(4, 2))
        if subtitle:
            tk.Label(card, text=subtitle, bg=CARD, fg=MUTED, font=(FONT, 10), justify="left",
                     wraplength=460).pack(anchor="w", pady=(0, 14))
        return card

    def _field(self, parent, label, value="", width=40):
        tk.Label(parent, text=label, bg=CARD, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w", pady=(6, 2))
        var = tk.StringVar(value=value)
        entry = tk.Entry(parent, textvariable=var, font=(FONT, 12), width=width, relief="solid", bd=1,
                         bg="white", fg=TEXT, insertbackground=TEXT, highlightthickness=0)
        entry.pack(anchor="w", ipady=4, fill=tk.X)
        return var, entry

    def _button(self, parent, text, cmd, color=BLUE, side=None):
        b = FlatButton(parent, text, cmd, color)
        if side:
            b.pack(side=side, padx=(0, 8))
        else:
            b.pack(anchor="w", pady=(12, 0))
        return b

    def _status_label(self, parent):
        lbl = tk.Label(parent, text="", bg=CARD, fg=MUTED, font=(FONT, 10), justify="left", wraplength=460)
        lbl.pack(anchor="w", pady=(12, 0))
        return lbl

    def _set_status(self, text, color=MUTED):
        if getattr(self, "status", None) is not None and self.status.winfo_exists():
            self.status.config(text=text, fg=color)

    def _show_register(self, message=""):
        card = self._new_card(
            "Start your 30-day free trial",
            "Register with your Gmail address, or your university or research-institute address for academic "
            "use. We'll email you a 6-digit code to confirm it. After activation the software works offline.")
        self.name_var, _ = self._field(card, "Full name")
        self.org_var, _ = self._field(card, "Organisation")
        self.email_var, self.email_entry = self._field(card, "E-mail (Gmail, or university / institute)",
                                                       self.client.saved_email)
        self.send_btn = self._button(card, "Send code", self._on_send_code)

        self.code_frame = tk.Frame(card, bg=CARD)
        self.code_var, _ = self._field(self.code_frame, "6-digit code from your email", width=12)
        row = tk.Frame(self.code_frame, bg=CARD)
        row.pack(anchor="w", pady=(12, 0))
        self.activate_btn = self._button(row, "Activate", self._on_activate, GREEN, side=tk.LEFT)
        self._button(row, "Resend code", self._on_send_code, MUTED, side=tk.LEFT)

        self.status = self._status_label(card)
        tk.Label(card, text=f"Need help? Email {cfg.RENEWAL_EMAIL}", bg=CARD, fg=MUTED,
                 font=(FONT, 9)).pack(anchor="w", pady=(14, 0))
        if message:
            self._set_status(message, RED)

    def _show_blocked(self, state: LicenceState, message=""):
        if state.reason == "expired":
            title = "Your licence has expired"
            sub = (f"The licence for {state.email} ended on {state.expiry:%d %b %Y}. "
                   "Renew online, or request a renewal and we'll reply from "
                   f"{cfg.RENEWAL_EMAIL}. Once it is renewed, press Check again.")
        elif state.reason == "blocked":
            title = "Your licence is suspended"
            sub = f"Please contact {cfg.RENEWAL_EMAIL} about the licence for {state.email}."
        elif state.reason == "clock":
            title = "Check your computer's date"
            sub = ("Your computer's clock appears to be set earlier than the last time SpectraFind ran. "
                   "Correct the date and time, then press Check again.")
        else:
            title = "Licence problem"
            sub = ("The licence on this computer could not be verified. Connect to the internet and press "
                   f"Check again, or register again. Contact {cfg.RENEWAL_EMAIL} if this continues.")
        card = self._new_card(title, sub)

        if state.reason == "expired":
            self.pay_frame = tk.Frame(card, bg=CARD)
            self.pay_frame.pack(anchor="w", fill=tk.X)
            tk.Label(self.pay_frame, text="Loading renewal options…", bg=CARD, fg=MUTED,
                     font=(FONT, 10)).pack(anchor="w")
            self._run(self.client.list_plans, self._after_plans, quiet=True)

        if state.reason == "expired" and self.client.academic_eligible:
            acad = tk.Frame(card, bg=CARD)
            acad.pack(anchor="w", fill=tk.X)
            tk.Label(acad, text="Academic use: free licence for your next research project", bg=CARD, fg=TEXT,
                     font=(FONT, 10, "bold")).pack(anchor="w")
            self._button(acad, "Apply for a free academic licence", self._on_academic, GREEN)
            tk.Frame(acad, bg="#E2E8F0", height=1).pack(fill=tk.X, pady=(14, 4))

        if state.reason in ("expired", "blocked"):
            tk.Label(card, text="Message to METASPEQ (optional)", bg=CARD, fg=TEXT,
                     font=(FONT, 10, "bold")).pack(anchor="w", pady=(6, 2))
            self.msg_text = tk.Text(card, width=52, height=4, font=(FONT, 10), relief="solid", bd=1,
                                    bg="white", fg=TEXT, insertbackground=TEXT, highlightthickness=0)
            self.msg_text.pack(anchor="w", fill=tk.X)
        row = tk.Frame(card, bg=CARD)
        row.pack(anchor="w", pady=(12, 0))
        if state.reason in ("expired", "blocked"):
            self._button(row, "Request renewal", self._on_request_renewal, BLUE, side=tk.LEFT)
        self._button(row, "Check again", self._on_check_again, GREEN, side=tk.LEFT)
        if state.reason in ("expired", "blocked"):
            self._button(row, "Email us", lambda: self._open_mail(state), MUTED, side=tk.LEFT)
        if state.reason == "invalid":
            self._button(row, "Register again", self._on_register_again, MUTED, side=tk.LEFT)
        self.status = self._status_label(card)
        self._shown_state = state
        if message:
            self._set_status(message, RED)

    # ───────────────────────── actions ─────────────────────────

    def _on_send_code(self):
        email = self.email_var.get().strip().lower()
        if not self.name_var.get().strip():
            self._set_status("Please enter your name.", RED)
            return
        if not (email.endswith(("@gmail.com", "@googlemail.com")) or cfg.is_academic_email(email)):
            if "@" not in email or "." not in email.rpartition("@")[2]:
                self._set_status("Please enter a valid e-mail address.", RED)
                return
            # Not a known academic domain: the licence server decides (it may know more institutions).
        if not self.client.agreement_accepted:
            if not self.show_beta_agreement_modal():
                self._set_status("You need to accept the licence agreement to continue.", RED)
                return
            self.client.accept_agreement()
        self.send_btn.config(state="disabled")
        self._set_status("Sending code…")
        self._run(self.client.request_code, self._after_send_code, email)

    def _after_send_code(self, message, error):
        if self.send_btn.winfo_exists():
            self.send_btn.config(state="normal")
        if error:
            self._set_status(str(error), RED)
            return
        self.code_frame.pack(anchor="w", fill=tk.X, before=self.status)
        self._set_status(message or "Code sent. Check your inbox (and spam folder).", GREEN)

    def _on_activate(self):
        code = self.code_var.get().strip()
        if not (code.isdigit() and len(code) == 6):
            self._set_status("The code is 6 digits.", RED)
            return
        self.activate_btn.config(state="disabled")
        self._set_status("Activating…")
        self._run(self.client.verify_code, self._after_activate,
                  self.email_var.get(), code, self.name_var.get(), self.org_var.get())

    def _after_activate(self, result, error):
        if self.activate_btn.winfo_exists():
            self.activate_btn.config(state="normal")
        if error:
            self._set_status(str(error), RED)
            return
        state, message = result
        if state.valid:
            messagebox.showinfo("Licence activated",
                                f"{message}\n\nLicensed to {state.email} until {state.expiry:%d %b %Y}.")
            self._start_app(state)
        else:
            self._show_blocked(state)

    def _after_plans(self, plans, error):
        frame = getattr(self, "pay_frame", None)
        if frame is None or not frame.winfo_exists():
            return
        for w in frame.winfo_children():
            w.destroy()
        if error is not None:
            tk.Label(frame, text="Connect to the internet to renew online.", bg=CARD, fg=MUTED,
                     font=(FONT, 10)).pack(anchor="w", pady=(0, 6))
            return
        if not plans:
            frame.pack_forget()      # online payment switched off: email renewal only
            return
        tk.Label(frame, text="Renew online (UPI, card or net banking, via Razorpay)", bg=CARD, fg=TEXT,
                 font=(FONT, 10, "bold")).pack(anchor="w", pady=(0, 2))
        self.plan_var = tk.StringVar(value=plans[-1]["id"])
        for p in plans:
            label = f"{'Academic · ' if p.get('academic') else ''}{p['name']}  –  ₹{p['amount_inr']:,.0f}"
            if p.get("description"):
                label += f"   ({p['description']})"
            tk.Radiobutton(frame, text=label, variable=self.plan_var, value=p["id"], bg=CARD, fg=TEXT,
                           activebackground=CARD, selectcolor="white", font=(FONT, 10),
                           anchor="w").pack(anchor="w")
        self.pay_btn = self._button(frame, "Pay online", self._on_pay, GREEN)
        tk.Frame(frame, bg="#E2E8F0", height=1).pack(fill=tk.X, pady=(14, 4))

    def _on_academic(self):
        open_academic_dialog(self.root, self.client, self._after_academic)

    def _after_academic(self, state, message):
        if self.app_started:
            self._update_title(state)
            messagebox.showinfo("Academic licence", message)
            return
        if state.valid:
            messagebox.showinfo("Academic licence", f"{message}\n\nLicensed to {state.email} until {state.expiry:%d %b %Y}.")
            self._start_app(state)
        else:
            self._show_blocked(state)

    def _on_pay(self):
        self.pay_btn.config(state="disabled")
        self._set_status("Opening the Razorpay payment page…")
        self._run(self.client.create_payment, self._after_pay, self.plan_var.get())

    def _after_pay(self, url, error):
        if getattr(self, "pay_btn", None) is not None and self.pay_btn.winfo_exists():
            self.pay_btn.config(state="normal")
        if error:
            self._set_status(str(error), RED)
            return
        webbrowser.open(url)
        self._set_status("The Razorpay payment page has opened in your browser. After paying, press Check again.", GREEN)

    def _on_check_again(self):
        self._set_status("Checking your licence…")
        self._run(self.client.checkin, self._after_checkin)

    def _after_checkin(self, state, error):
        if self.app_started:
            return
        if error:
            if isinstance(error, ServerRefused) and error.code in ("not_registered", "other_machine"):
                self._show_register(str(error))
            else:
                self._set_status(str(error), RED)
            return
        if state.valid:
            prev = getattr(self, "_shown_state", None)
            if prev is not None and prev.reason == "expired":
                messagebox.showinfo("Licence renewed", f"Thank you. Your licence is valid until {state.expiry:%d %b %Y}.")
            self._start_app(state)
        else:
            self._show_blocked(state, "Not renewed yet." if state.reason == "expired" else "")

    def _after_background_checkin(self, state, error):
        # The app is already running. Only update the title; a block or expiry takes effect next launch.
        if state is not None and state.valid:
            self._update_title(state)

    def _on_request_renewal(self):
        msg = self.msg_text.get("1.0", tk.END).strip() if hasattr(self, "msg_text") else ""
        self._set_status("Sending your renewal request…")
        self._run(self.client.request_renewal, self._after_renewal, msg)

    def _after_renewal(self, message, error):
        if error:
            if isinstance(error, ServerUnavailable):
                self._set_status("You're offline. We've opened an email to us instead; send it when you're online.", RED)
                self._open_mail(getattr(self, "_shown_state", None))
            else:
                self._set_status(str(error), RED)
            return
        self._set_status(message, GREEN)

    def _on_register_again(self):
        self.client.forget()
        self._show_register()

    def _open_mail(self, state):
        email = state.email if state else self.client.saved_email
        exp = f"{state.expiry:%Y-%m-%d}" if state and state.expiry else "unknown"
        body = (f"Hello METASPEQ,\n\nPlease renew my SpectraFind licence.\n\n"
                f"E-mail: {email}\nComputer ID: {self.client.machine_id}\nCurrent expiry: {exp}\n"
                f"Version: {cfg.APP_VERSION}\n")
        url = "mailto:{}?subject={}&body={}".format(
            cfg.RENEWAL_EMAIL, urllib.parse.quote("SpectraFind licence renewal"), urllib.parse.quote(body))
        webbrowser.open(url)

    # ───────────────────────── app start ─────────────────────────

    def _start_app(self, state: LicenceState):
        if self.app_started:
            return
        self.app_started = True
        self.licence_state = state
        licence_tier.set_tier(state.tier)
        self._drop_frame()
        self.app.licence_state = state
        self._update_title(state)
        self.app.initialize_main_app()

    def _drop_frame(self):
        if self.frame is not None:
            self.frame.destroy()
            self.frame = None
        # Free the old screen's Tk objects now, on the UI thread. Left to the cyclic garbage collector they
        # could be finalised on a check-in thread, which makes Tcl abort the process.
        gc.collect()

    def _update_title(self, state: LicenceState):
        self.licence_state = state
        self.app.licence_state = state
        licence_tier.set_tier(state.tier)
        kind = "Trial" if state.status == "TRIAL" else ("Academic" if state.is_academic else "Licensed")
        days = state.days_left()
        tail = f"{kind} – {state.email} – {days} day{'s' if days != 1 else ''} left"
        try:
            self.root.title(f"SpectraFind  |  {tail}")
        except tk.TclError:
            pass
        if getattr(self.app, "_licence_labels", None):
            try:
                self.app.refresh_licence_card()
            except tk.TclError:
                pass

    def _set_icon(self):
        ico = get_asset_path(ICO_NAME)
        if os.path.exists(ico):
            try:
                self.root.iconbitmap(ico)
            except Exception:
                pass


class FlatButton(tk.Label):
    """A coloured button drawn as a Label: tk.Button ignores its colours on macOS, a Label renders the same
    everywhere. Supports config(state="disabled"|"normal") like a Button."""

    def __init__(self, parent, text, command, color):
        super().__init__(parent, text=text, bg=color, fg="white", font=(FONT, 11, "bold"), padx=16, pady=6,
                         cursor="hand2", disabledforeground="#E2E8F0")
        self._command, self._color = command, color
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>", lambda e: self["state"] != "disabled" and super(FlatButton, self).config(bg=_darker(color)))
        self.bind("<Leave>", lambda e: super(FlatButton, self).config(bg=self._color if self["state"] != "disabled" else "#94A3B8"))

    def _click(self, _event):
        if self["state"] != "disabled":
            self._command()

    def config(self, cnf=None, **kw):
        if kw.get("state") == "disabled":
            kw.setdefault("bg", "#94A3B8")
            kw.setdefault("cursor", "arrow")
        elif kw.get("state") == "normal":
            kw.setdefault("bg", self._color)
            kw.setdefault("cursor", "hand2")
        return super().config(cnf, **kw)

    configure = config


def _darker(hex_color, f=0.85):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))


def _close_splash():
    try:
        import pyi_splash
        pyi_splash.close()
    except Exception:
        pass
    try:
        import tempfile
        if "NUITKA_ONEFILE_PARENT" in os.environ:
            f = os.path.join(tempfile.gettempdir(),
                             "onefile_%d_splash_feedback.tmp" % int(os.environ["NUITKA_ONEFILE_PARENT"]))
            if os.path.exists(f):
                os.unlink(f)
    except Exception:
        pass
