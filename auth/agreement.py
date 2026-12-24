# auth/agreement.py
# ═══════════════════════════════════════════════════════════════════════
# Beta test & end user licence agreement modal (shown once, before registration)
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
            tk.Label(header_text_frame, text="Beta Test & End User License Agreement", 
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
            legal_text = """SPECTRAFIND™ – BETA TEST AGREEMENT

    IMPORTANT – READ CAREFULLY: By downloading, installing, or using the SpectraFind beta software (the "Software"), you agree to be bound by the terms of this Beta Test Agreement (the "Agreement"). If you do not agree to these terms, do not install or use the Software.
    This Agreement is between you (the "Tester") and Ayudyog Private Limited, Kolkata, India ("Licensor").

    1. NATURE OF THE SOFTWARE
    The Software is pre-release "beta" software. It is incomplete, may contain bugs, glitches, or errors, and is not expected to operate at the level of performance of a final, commercial product. The Software is provided strictly for testing and evaluation purposes.

    2. HARDWARE AND EQUIPMENT LIABILITY
    The Software is designed to interface with third-party hardware, including but not limited to spectrometry sensors (e.g., Hamamatsu) and microcontrollers (e.g., Arduino) controlling physical peripherals like motors, fans, and light sources.

    Assumption of Risk: You acknowledge that bugs in the beta Software could result in unexpected hardware behavior, including electrical issues, continuous motor operation, or sensor degradation.
    Disclaimer of Hardware Damage: Licensor shall not be held liable for any physical damage, loss of calibration, or destruction of any hardware, sensors, computers, or testing materials connected to or operated by the Software.

    3. PREDICTIONS AND MACHINE LEARNING OUTPUTS
    The Software utilizes machine learning models (including Artificial Neural Networks, Support Vector Machines, and PLS Regression) for spectral data analysis.

    All calibrations, predictions, and descriptive statistics generated by the Software are for experimental validation only.
    You agree not to use the outputs of this Software for any production, commercial, medical, or safety-critical decision-making.

    4. DATA COLLECTION AND PRIVACY
    To prevent unauthorized use and enforce licensing, the Software contains a remote authentication module. By using the Software, you explicitly consent to the collection and remote transmission of the following data:

    • Your name, organisation and Gmail address.
    • An anonymised identifier of your computer (a one-way hash of its Windows machine ID).
    • Your computer's name, local IP address and public IP address.
    • The Software version and the dates of activation and licence check-ins.

    This data is stored in METASPEQ's licence register and is used only to issue, renew and enforce your licence, including ensuring one licence runs on one computer. To ask for your data to be removed, email info@metaspeq.com.

    5. FEEDBACK AND INTELLECTUAL PROPERTY
    You agree to report any flaws, errors, or bugs to Licensor. All feedback, bug reports, feature suggestions, or performance data you provide becomes the exclusive property of Ayudyog Private Limited. You assign all rights, title, and interest in such feedback to Licensor without any right to compensation or royalties.

    OWNERSHIP AND TRADEMARK
    The Software, including its source code, algorithms, user interface, documentation and reports, is the intellectual property of Ayudyog Private Limited, Kolkata, India. SpectraFind™ is a trademark of Ayudyog Private Limited. This Agreement grants a licence to use the Software; it does not transfer any ownership or any right to use the SpectraFind name or marks.

    6. CONFIDENTIALITY (NDA)
    The features, user interface, ML methodologies, hardware integration techniques, and performance metrics of the Software are confidential trade secrets of Licensor. You agree not to:

    • Share screenshots, videos, or recordings of the Software with any third party.
    • Discuss the features or performance of the Software on public forums, social media, or blogs.
    • Reverse-engineer, decompile, or attempt to extract the source code or machine learning models (.joblib, .pkl, .h5) generated or utilized by the Software.

    7. DISCLAIMER OF WARRANTIES
    THE SOFTWARE IS PROVIDED "AS IS" AND "AS AVAILABLE" WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED. LICENSOR DISCLAIMS ALL WARRANTIES, INCLUDING IMPLIED WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, AND NON-INFRINGEMENT.

    8. LIMITATION OF LIABILITY
    IN NO EVENT SHALL AYUDYOG PRIVATE LIMITED BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; HARDWARE DAMAGE; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

    9. TERM AND TERMINATION
    This Agreement is effective until terminated. Licensor reserves the right to revoke your access to the Software, invalidate your user account, or terminate this beta test at any time, for any reason, without notice. Upon termination or expiration of your testing license, you must immediately cease using the Software and delete all copies from your devices."""

            agreement_text.insert(tk.END, legal_text)
            agreement_text.config(state="disabled") # Make it read-only
            
            # Wait for the modal window to be closed before continuing the code
            self.root.wait_window(modal)
            
            return self.accepted_agreement

