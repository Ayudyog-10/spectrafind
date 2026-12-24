# ui/styles.py
# ═══════════════════════════════════════════════════════════════
# StylesMixin: All ttk Style configurations
# ═══════════════════════════════════════════════════════════════

from tkinter import ttk
from config.constants import BUTTON_COLOR


class StylesMixin:
    """Mixin providing configure_styles() for the CalibrationApp."""

    def configure_styles(self):

        # 🎨 Apply Custom Styles  
        self.style = ttk.Style()
        if "clam" in self.style.theme_names():
            self.style.theme_use("clam")

        # ====================================================================
        # 1. YOUR ORIGINAL STYLES (Kept exactly as they were!)
        # ====================================================================
        # 🏷️ Notebook (Tabs) Styles  
        self.style.configure("TNotebook", background="#f4f4f4", borderwidth=5)

        self.style.configure("TNotebook.Tab",
                            background="#e0e0e0",
                            font=("Arial", 12),
                            padding=(10, 5),
                            focuscolor=self.style.lookup("TNotebook.Tab", "white"))  # Remove focus outline

        self.style.map("TNotebook.Tab", background=[("selected", "#ffffff")])

        # 🔘 Button Styles  
        self.style.configure("Custom.TButton",
                            font=("Arial", 11, "bold"),
                            padding=(10, 5),
                            foreground="white",
                            background=BUTTON_COLOR,
                            relief="groove",
                            focuscolor=self.style.lookup("Custom.TButton", "white"))

        self.style.map("Custom.TButton",
                    background=[("active", "#2980b9"), ("pressed", "#1f618d")],
                    foreground=[("active", "black")])

        # 🔵 Primary Blue Button
        self.style.configure("Blue.TButton", background="#1f4e79", foreground="white", font=("Segoe UI", 10, "bold"), padding=6)
        self.style.map("Blue.TButton", background=[("active", "#2e75b6")])

        # 🟢 Success Green Button
        self.style.configure("Green.TButton", background="#2e7d32", foreground="white", font=("Segoe UI", 10, "bold"), padding=6)
        self.style.map("Green.TButton", background=[("active", "#43a047")])

        # 🔴 Danger Red Button
        self.style.configure("Red.TButton", background="#c62828", foreground="white", font=("Segoe UI", 10, "bold"), padding=6)
        self.style.map("Red.TButton", background=[("active", "#e53935")])

        # 🟣 File Purple Button
        self.style.configure("Purple.TButton", background="#6a1b9a", foreground="white", font=("Segoe UI", 10, "bold"), padding=6)
        self.style.map("Purple.TButton", background=[("active", "#8e24aa")])

        # 🟡 Highlight Orange Button
        self.style.configure("Orange.TButton", background="#ef6c00", foreground="white", font=("Segoe UI", 10, "bold"), padding=6)
        self.style.map("Orange.TButton", background=[("active", "#fb8c00")])

        # 🏷️ Label Styles  
        self.style.configure("Custom.TLabel", font=("Arial", 12), background="white", foreground="#333", focuscolor="white")

        # 🖼️ Frame Styles  
        self.style.configure("Custom.TFrame", background="white", focuscolor="white")

        # 📋 Combobox Styles  
        self.style.configure("Custom.TCombobox",
                            font=("Arial", 12), padding=2, foreground="black",
                            background="white", fieldbackground="lightgray", focuscolor="white")
        
        # 🔹 Small Compact Button (for + / -)
        self.style.configure("Small.TButton", font=("Segoe UI", 8, "bold"), padding=(4, 2), relief="groove")
        self.style.map("Small.TButton", background=[("active", "#d6eaf8"), ("pressed", "#aed6f1")], foreground=[("active", "black")])

        # ====================================================================
        # 2. NEW MASTERCLASS STYLES (Added for the Data Preview Dashboard)
        # ====================================================================
        CARD_BG = "#FFFFFF"        # White (Cards/Panels)
        ACCENT = "#2563EB"         # Blue 600 (Primary actions)
        TEXT_MAIN = "#0F172A"      # Slate 900
        TEXT_MUTED = "#64748B"     # Slate 500

        # --- New Notebook Styling specifically for the Right Panel Tabs ---
        self.style.configure("Data.TNotebook", background="#F8FAFC", borderwidth=0)
        self.style.configure(
            "Data.TNotebook.Tab", 
            font=("Segoe UI", 11, "bold"), 
            padding=[20, 8], 
            background="#E2E8F0", 
            foreground=TEXT_MUTED,
            borderwidth=0,
            focuscolor="#F8FAFC"
        )
        self.style.map(
            "Data.TNotebook.Tab", 
            background=[("selected", CARD_BG)], 
            foreground=[("selected", ACCENT)]
        )

        # --- Premium Treeview (Tables) Styling ---
        self.style.configure(
            "Treeview", 
            background=CARD_BG, 
            foreground=TEXT_MAIN, 
            rowheight=30, 
            fieldbackground=CARD_BG,
            borderwidth=0,
            font=("Segoe UI", 10)
        )
        self.style.map("Treeview", background=[("selected", "#EFF6FF")], foreground=[("selected", ACCENT)])
        
        self.style.configure(
            "Treeview.Heading", 
            font=("Segoe UI", 10, "bold"), 
            background="#F1F5F9", 
            foreground=TEXT_MAIN,
            padding=5,
            borderwidth=1,
            relief="flat"
        )
        self.style.map("Treeview.Heading", background=[("active", "#E2E8F0")])

