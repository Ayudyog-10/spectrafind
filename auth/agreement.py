# auth/agreement.py
# ═══════════════════════════════════════════════════════════════════════
# End user licence agreement modal (shown once, before registration)
# ═══════════════════════════════════════════════════════════════════════

import os
import tkinter as tk
from tkinter import ttk

from config.settings import get_asset_path
from config.constants import ICO_NAME

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except Exception:
    PIL_AVAILABLE = False


def load_eula():
    """The end user licence agreement (EULA.txt), the same text the Windows installer shows."""
    for path in (get_asset_path("EULA.txt"),
                 os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "EULA.txt")):
        try:
            with open(path, encoding="utf-8") as f:
                return f.read()
        except OSError:
            continue
    return ("SpectraFind End User Licence Agreement\n\nThe agreement file is missing from this installation. "
            "Reinstall SpectraFind from the official download page before using it.")


class AgreementMixin:
    """Needs ``self.root``. ``show_beta_agreement_modal()`` returns True if the user accepted."""

    def show_beta_agreement_modal(self):

            # Create a new top-level window
            modal = tk.Toplevel(self.root)
            modal.title("Software License Agreement")
            modal.geometry("750x600")
            modal.configure(bg="#F4F6F9") # Soft, modern background color
            
            # Try to set the window icon to match the main app
            try:
                ico_path = get_asset_path(ICO_NAME)
                if os.path.exists(ico_path):
                    modal.iconbitmap(ico_path)
            except Exception:
                pass # Fails silently if icon is missing
            
            # Make the window modal (blocks interaction with the main login window)
            modal.transient(self.root)
            modal.grab_set()
            modal.focus_set()

            # Variable to track acceptance
            self.accepted_agreement = False

            # ==========================================
            # 1. HEADER AREA (Corporate Blue Banner + Logo)
            # ==========================================
            header_frame = tk.Frame(modal, bg="#004080", pady=10, padx=20)
            header_frame.pack(side=tk.TOP, fill=tk.X)
            
            # Load and place the logo using PIL
            try:
                logo_path = get_asset_path("LOGO.png") # Adjust filename if necessary
                if os.path.exists(logo_path):
                    if PIL_AVAILABLE:
                        img = Image.open(logo_path)
                        # Resize to fit nicely in the header (e.g., 50x50 pixels)
                        img = img.resize((50, 50), Image.Resampling.LANCZOS)
                        self.modal_logo = ImageTk.PhotoImage(img) # Keep reference to avoid garbage collection
                        
                        logo_label = tk.Label(header_frame, image=self.modal_logo, bg="#004080")
                        logo_label.pack(side=tk.LEFT, padx=(0, 15))
            except Exception as e:
                print(f"Could not load header logo: {e}")

            # Text container inside the header
            header_text_frame = tk.Frame(header_frame, bg="#004080")
            header_text_frame.pack(side=tk.LEFT, fill=tk.X)

            tk.Label(header_text_frame, text="SpectraFind™", 
                    font=("Segoe UI", 16, "bold"), bg="#004080", fg="#ffffff", anchor="w").pack(fill=tk.X)
            tk.Label(header_text_frame, text="End User Licence Agreement", 
                    font=("Segoe UI", 10), bg="#004080", fg="#cce6ff", anchor="w").pack(fill=tk.X)

            # ==========================================
            # 2. FOOTER AREA (Packed BEFORE Content to prevent disappearing)
            # ==========================================
            footer_frame = tk.Frame(modal, bg="#ffffff", pady=15, bd=1, relief="ridge")
            footer_frame.pack(side=tk.BOTTOM, fill=tk.X)

            check_var = tk.BooleanVar(value=False)

            # Logic to enable/disable the accept button
            def toggle_accept_btn():
                if check_var.get():
                    accept_btn.config(state="normal", bg="#28A745", cursor="hand2") # Active Green
                else:
                    accept_btn.config(state="disabled", bg="#CCCCCC", cursor="arrow") # Disabled Gray

            def on_accept():
                self.accepted_agreement = True
                modal.destroy()

            def on_decline():
                self.accepted_agreement = False
                modal.destroy()
                
            # Ensure clicking the 'X' window button acts as a decline
            modal.protocol("WM_DELETE_WINDOW", on_decline)

            # Checkbox (Left aligned)
            tk.Checkbutton(footer_frame, text=" I have read and accept the terms of the agreement.", 
                        variable=check_var, command=toggle_accept_btn, 
                        bg="#ffffff", activebackground="#ffffff", font=("Segoe UI", 10, "bold"), fg="#333333").pack(side=tk.LEFT, padx=20)

            # Buttons (Right aligned)
            accept_btn = tk.Button(footer_frame, text="Accept & Continue", command=on_accept, 
                                width=18, bg="#CCCCCC", fg="white", font=("Segoe UI", 10, "bold"), 
                                state="disabled", bd=0, pady=6)
            accept_btn.pack(side=tk.RIGHT, padx=20)

            decline_btn = tk.Button(footer_frame, text="Decline", command=on_decline, 
                                    width=12, bg="#DC3545", fg="white", font=("Segoe UI", 10, "bold"), 
                                    bd=0, pady=6, cursor="hand2")
            decline_btn.pack(side=tk.RIGHT, padx=5)

            # ==========================================
            # 3. CONTENT AREA (Scrollable Text)
            # ==========================================
            content_frame = tk.Frame(modal, bg="#F4F6F9", padx=20, pady=20)
            content_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
            
            # Inner container for the text box to give it a nice border
            text_container = tk.Frame(content_frame, bd=1, relief="solid", bg="#ffffff")
            text_container.pack(fill=tk.BOTH, expand=True)

            scrollbar = ttk.Scrollbar(text_container)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            
            # Text widget styling
            agreement_text = tk.Text(text_container, wrap="word", yscrollcommand=scrollbar.set, 
                                    font=("Consolas", 10), bg="#ffffff", fg="#444444", 
                                    padx=15, pady=15, spacing1=3, spacing2=3, relief="flat")
            agreement_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            scrollbar.config(command=agreement_text.yview)
            
            # The FULL Legal Text
            legal_text = load_eula()

            agreement_text.insert(tk.END, legal_text)
            agreement_text.config(state="disabled") # Make it read-only
            
            # Wait for the modal window to be closed before continuing the code
            self.root.wait_window(modal)
            
            return self.accepted_agreement

