# ui/tabs/load_data_tab.py
# ═══════════════════════════════════════════════════════════════
# LoadDataTabMixin: Load Data tab UI and event handlers
# ═══════════════════════════════════════════════════════════════

import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
import pandas as pd
import re

from core import readers
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

from config.settings import get_asset_path
from core import processing as pr


class LoadDataTabMixin:
    """Mixin providing create_load_data_tab() and related methods."""

    def create_load_data_tab(self):
        
        # 🎨 Define stylish colors
        BACKGROUND_COLOR = "#f4f4f4"
        BUTTON_HOVER_COLOR = "#1B4F72"
        FRAME_COLOR = "#e0e0e0"
        TEXT_COLOR = "#333"

        # 🛠 Main Frame with Styling
        main_frame = tk.Frame(self.tab_load_data, bg=BACKGROUND_COLOR, padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        main_frame.grid_rowconfigure(0, weight=1)
        # Adding uniform="main_split" permanently locks the ratio so the table can't crush the left panel!
        main_frame.grid_columnconfigure(0, weight=2, uniform="main_split")
        main_frame.grid_columnconfigure(1, weight=3, uniform="main_split")

        # =====================================================
        # 🛠 LEFT PANEL (Scrollable)
        # =====================================================
        left_container = tk.Frame(main_frame, bg=BACKGROUND_COLOR)
        left_container.grid(row=0, column=0, sticky="nswe")

        canvas = tk.Canvas(left_container, bg=BACKGROUND_COLOR, highlightthickness=0)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(left_container, orient="vertical", command=canvas.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.configure(yscrollcommand=scrollbar.set)

        button_frame = tk.Frame(canvas, bg=FRAME_COLOR, padx=10, pady=10, bd=2, relief="ridge")
        canvas_window = canvas.create_window((0, 0), window=button_frame, anchor="nw")

        def on_configure(event): canvas.configure(scrollregion=canvas.bbox("all"))
        button_frame.bind("<Configure>", on_configure)

        def resize_frame(event): canvas.itemconfig(canvas_window, width=event.width)
        canvas.bind("<Configure>", resize_frame)  

        for i in range(6):
            button_frame.columnconfigure(i, weight=1)
            button_frame.rowconfigure(i, weight=1)

        # --- File Information Panel ---
        BG_MAIN = "#eef4fb"
        CARD_BG = "#ffffff"
        TITLE_COLOR = "#1f4e79"
        LABEL_COLOR = "#34495e"
        ACCENT = "#d6e9ff"

        file_info_frame = tk.LabelFrame(button_frame, text="  📂 File Information  ", bg=BG_MAIN, fg=TITLE_COLOR, font=("Segoe UI", 12, "bold"), padx=12, pady=10, bd=2, relief="groove")
        file_info_frame.grid(row=0, column=0, columnspan=2, padx=10, pady=(30,10), sticky="nsew")
        file_info_frame.grid_columnconfigure(0, weight=1)

        quick = tk.Frame(file_info_frame, bg=CARD_BG, bd=1, relief="solid")
        quick.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        quick.columnconfigure(0, weight=1); quick.columnconfigure(1, weight=1)
        tk.Label(quick, text="Quick import: any spectral format", bg=CARD_BG, fg=TITLE_COLOR,
                 font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(8, 2))
        tk.Label(quick, text="Instrument exports (JCAMP-DX, SPC, OPUS, SPA, ASD, ProcSpec), MATLAB, CSV/TXT/Excel in "
                 "any layout, folders and ZIPs. Wavelengths, sample IDs and reference columns are detected; the "
                 "fields below are filled in for you.", bg=CARD_BG, fg=LABEL_COLOR, font=("Segoe UI", 8),
                 justify="left", wraplength=230).grid(row=1, column=0, columnspan=2, sticky="w", padx=10)
        ttk.Button(quick, text="Files / ZIP…", command=self.import_spectra, style="Custom.TButton").grid(
            row=2, column=0, sticky="ew", padx=(10, 4), pady=8)
        ttk.Button(quick, text="Folder…", command=lambda: self.import_spectra(folder=True),
                   style="Custom.TButton").grid(row=2, column=1, sticky="ew", padx=(4, 10), pady=8)
        tk.Label(file_info_frame, text="Or load a table and set the columns yourself:", bg=BG_MAIN, fg=LABEL_COLOR,
                 font=("Segoe UI", 9)).grid(row=1, column=0, sticky="w", padx=10, pady=(6, 0))

        card = tk.Frame(file_info_frame, bg=CARD_BG, bd=2, relief="ridge")
        card.grid(row=2, column=0, sticky="nsew", padx=8, pady=8)
        for i in range(4): card.grid_columnconfigure(i, weight=1)

        # Header Section
        self.toggle_header = tk.StringVar(value="None")
        header_box = tk.Frame(card, bg=ACCENT, bd=1, relief="solid")
        header_box.grid(row=0, column=0, columnspan=4, sticky="ew", padx=5, pady=5)
        tk.Label(header_box, text="Header Available:", bg=ACCENT, fg=TITLE_COLOR, font=("Segoe UI", 10, "bold")).grid(row=0, column=0, padx=10, pady=8, sticky="w")
        tk.Radiobutton(header_box, text="Yes", variable=self.toggle_header, value="Yes", bg=ACCENT, font=("Segoe UI", 9), selectcolor="#bcdcff").grid(row=0, column=1, padx=10)
        tk.Radiobutton(header_box, text="No", variable=self.toggle_header, value="No", bg=ACCENT, font=("Segoe UI", 9), selectcolor="#bcdcff").grid(row=0, column=2, padx=10)

        # Reference Columns
        ref_box = tk.Frame(card, bg="#f7fbff", bd=1, relief="solid")
        ref_box.grid(row=1, column=0, columnspan=4, sticky="ew", padx=5, pady=8)
        tk.Label(ref_box, text="Reference Columns", bg="#f7fbff", fg=TITLE_COLOR, font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=4, sticky="w", padx=10, pady=5)
        
        self.start_reference_column = tk.IntVar(value=0)
        self.end_reference_column = tk.IntVar(value=0)
        tk.Label(ref_box, text="Start:", bg="#f7fbff", fg=LABEL_COLOR, font=("Segoe UI", 9)).grid(row=1, column=0, padx=5, pady=5, sticky="e")
        ttk.Entry(ref_box, textvariable=self.start_reference_column, width=10).grid(row=1, column=1, padx=5)
        tk.Label(ref_box, text="End:", bg="#f7fbff", fg=LABEL_COLOR, font=("Segoe UI", 9)).grid(row=1, column=2, padx=5, pady=5, sticky="e")
        ttk.Entry(ref_box, textvariable=self.end_reference_column, width=10).grid(row=1, column=3, padx=5)

        # Spectrum Columns
        spec_box = tk.Frame(card, bg="#f0fff4", bd=1, relief="solid")
        spec_box.grid(row=2, column=0, columnspan=4, sticky="ew", padx=5, pady=8)
        tk.Label(spec_box, text="Spectrum Columns", bg="#f0fff4", fg="#2e7d32", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=4, sticky="w", padx=10, pady=5)
        
        self.start_spcetrum_column = tk.IntVar(value=0)
        self.end_spectrum_column = tk.IntVar(value=0)
        tk.Label(spec_box, text="Start:", bg="#f0fff4", fg=LABEL_COLOR, font=("Segoe UI", 9)).grid(row=1, column=0, padx=5, pady=5, sticky="e")
        ttk.Entry(spec_box, textvariable=self.start_spcetrum_column, width=10).grid(row=1, column=1, padx=5)
        tk.Label(spec_box, text="End:", bg="#f0fff4", fg=LABEL_COLOR, font=("Segoe UI", 9)).grid(row=1, column=2, padx=5, pady=5, sticky="e")
        ttk.Entry(spec_box, textvariable=self.end_spectrum_column, width=10).grid(row=1, column=3, padx=5)

        # Sample ID column (optional): replicate scans of one sample share an ID and stay together
        sid_box = tk.Frame(card, bg="#fff8e6", bd=1, relief="solid")
        sid_box.grid(row=3, column=0, columnspan=4, sticky="ew", padx=5, pady=8)
        tk.Label(sid_box, text="Sample ID Column (optional)", bg="#fff8e6", fg=TITLE_COLOR,
                 font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=4, sticky="w", padx=10, pady=5)
        self.sample_id_column = tk.IntVar(value=0)
        tk.Label(sid_box, text="Column:", bg="#fff8e6", fg=LABEL_COLOR, font=("Segoe UI", 9)).grid(row=1, column=0, padx=5, pady=5, sticky="e")
        ttk.Entry(sid_box, textvariable=self.sample_id_column, width=10).grid(row=1, column=1, padx=5)
        tk.Label(sid_box, text="0 = none. Rows with the same ID are replicate scans of one sample and are kept "
                 "together in test sets and cross-validation.",
                 bg="#fff8e6", fg=LABEL_COLOR, font=("Segoe UI", 8), justify="left", wraplength=300).grid(
                     row=2, column=0, columnspan=4, padx=10, pady=(0, 6), sticky="w")

        # --- Actions Panel ---
        action_frame = tk.LabelFrame(button_frame, text="  Actions  ", bg=BG_MAIN, fg=TITLE_COLOR, font=("Segoe UI", 11, "bold"), bd=1, relief="solid", padx=10, pady=10)
        action_frame.grid(row=5, column=0, columnspan=2, sticky="ew", padx=10, pady=10)
        for i in range(2): action_frame.columnconfigure(i, weight=1)

        self.btn_load = ttk.Button(action_frame, text="📚 Load Data", command=self.load_data, style="Custom.TButton")
        self.btn_load.grid(row=0, column=0, padx=5, pady=5, sticky="ew")

        self.btn_wavelength = ttk.Button(action_frame, text="📈 Load Wavelength", command=self.load_wavelength, style="Custom.TButton")
        self.btn_wavelength.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        self.btn_plot = ttk.Button(action_frame, text="📊 Plot Data", command=self.plot_data, style="Custom.TButton")
        self.btn_plot.grid(row=1, column=0, padx=5, pady=5, sticky="ew")

        # Replaced "Preview" with "Refresh Tables" to update the Notebook tabs manually if needed
        self.btn_refresh = ttk.Button(action_frame, text="🔄 Refresh Tables", command=self.refresh_notebook_tables, style="Custom.TButton")
        self.btn_refresh.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        # === RESET TO ORIGINAL DATA BUTTON ===
        self.btn_reset_data = ttk.Button(action_frame, text="🔙 Reset to Original Data", command=self.reset_to_original_data, style="Custom.TButton")
        self.btn_reset_data.grid(row=2, column=0, columnspan=2, padx=5, pady=5, sticky="ew")

        # === DATA STATUS INDICATOR (Scrollable) ===
        status_box = tk.Frame(button_frame, bg="#dff0d8", bd=1, relief="solid")
        status_box.grid(row=6, column=0, columnspan=2, sticky="ew", padx=10, pady=(5, 10))
        status_box.grid_columnconfigure(1, weight=1)

        tk.Label(status_box, text="📌 Data Status:", bg="#dff0d8", fg="#3c763d", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, padx=10, pady=5, sticky="w")

        # Scrollable text widget for long status strings
        status_text_frame = tk.Frame(status_box, bg="#dff0d8")
        status_text_frame.grid(row=0, column=1, padx=(0, 10), pady=5, sticky="ew")

        self.data_status_text = tk.Text(
            status_text_frame, height=1, wrap="none",
            bg="#dff0d8", fg="#31708f", font=("Segoe UI", 10, "bold"),
            bd=0, highlightthickness=0, relief="flat",
            cursor="arrow"
        )
        self.data_status_text.insert("1.0", "RAW (No data loaded)")
        self.data_status_text.config(state="disabled")
        self.data_status_text.pack(side=tk.TOP, fill=tk.X, expand=True)

        status_scrollbar = ttk.Scrollbar(status_text_frame, orient="horizontal", command=self.data_status_text.xview)
        self.data_status_text.config(xscrollcommand=status_scrollbar.set)
        status_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)

        # --- Wavelength Cutter ---
        wavelength_cutter_frame = tk.LabelFrame(button_frame, text="🔪 Wavelength Selection", bg="#f5f6fa", fg="black", font=("Arial", 10, "bold"), padx=10, pady=10, bd=2, relief="groove")
        wavelength_cutter_frame.grid(row=11, column=0, columnspan=2, padx=10, pady=(40,10), sticky="sew")
        for i in range(6):
            wavelength_cutter_frame.columnconfigure(i, weight=1)
            wavelength_cutter_frame.rowconfigure(i, weight=1)

        input_frame = tk.Frame(wavelength_cutter_frame, bg="#dcdde1", padx=10, pady=10, relief="ridge", bd=1)
        input_frame.grid(row=0, column=0, columnspan=4, sticky="nsew", padx=5, pady=5)
        for i in range(6):
            input_frame.columnconfigure(i, weight=1)
            input_frame.rowconfigure(i, weight=1)

        self.wavelength_ranges = []
        self.range_row_index = 0

        def add_range():
            s, e, r = tk.IntVar(value=0), tk.IntVar(value=0), self.range_row_index
            ttk.Label(input_frame, text=f"Start WL {r+1}").grid(row=r, column=0, padx=5, pady=3, sticky="w")
            ttk.Entry(input_frame, textvariable=s, width=10).grid(row=r, column=1, padx=5, pady=3)
            ttk.Label(input_frame, text=f"End WL {r+1}").grid(row=r, column=2, padx=5, pady=3, sticky="w")
            ttk.Entry(input_frame, textvariable=e, width=10).grid(row=r, column=3, padx=5, pady=3)
            self.wavelength_ranges.append((s, e))
            self.range_row_index += 1

        def remove_range():
            if self.range_row_index == 0: return
            self.range_row_index -= 1
            self.wavelength_ranges.pop()
            for widget in input_frame.grid_slaves(row=self.range_row_index): widget.destroy()

        for _ in range(1): add_range()

        button_frame_cut = tk.Frame(wavelength_cutter_frame, bg="#ecf0f1", padx=5, pady=5)
        button_frame_cut.grid(row=1, column=0, columnspan=4, sticky="nsew")
        for i in range(2):
            button_frame_cut.columnconfigure(i, weight=1)
            button_frame_cut.rowconfigure(i, weight=1)

        ttk.Button(button_frame_cut, text="➕ Add", command=add_range, style="Custom.TButton").grid(row=0, column=0, padx=8, pady=5, sticky="ew")
        ttk.Button(button_frame_cut, text="➖ Remove", command=remove_range, style="Custom.TButton").grid(row=0, column=1, padx=8, pady=5, sticky="ew")
        ttk.Button(button_frame_cut, text="📂 Select Data", command=self.load_data_selection, style="Custom.TButton").grid(row=1, column=0, padx=8, pady=5, sticky="ew")
        ttk.Button(button_frame_cut, text="💾 Save Data", command=self.save_wave, style="Custom.TButton").grid(row=1, column=1, padx=8, pady=5, sticky="ew")

        # =====================================================
        # 📊 RIGHT PANEL: THE NEW TABBED NOTEBOOK
        # =====================================================
        right_panel = tk.Frame(main_frame, bg=BACKGROUND_COLOR)
        right_panel.grid(row=0, column=1, sticky="nswe", padx=10)

        # Title exactly like the image
        title_lbl = tk.Label(right_panel, text="📊 Data Preview & Raw Spectra", bg=BACKGROUND_COLOR, fg="#1f4e79", font=("Segoe UI", 16, "bold"))
        title_lbl.pack(anchor="w", pady=(0, 10))

        # Notebook Style
        style = ttk.Style()
        style.configure("Data.TNotebook.Tab", font=("Segoe UI", 11, "bold"), padding=[15, 5])
        style.map("Data.TNotebook.Tab", background=[("selected", "#1a73e8")], foreground=[("selected", "white")])

        self.data_notebook = ttk.Notebook(right_panel, style="Data.TNotebook")
        self.data_notebook.pack(fill=tk.BOTH, expand=True)

        # 🟢 Tab 1: Spectra Plot
        self.tab_spectra_plot = tk.Frame(self.data_notebook, bg="white")
        self.data_notebook.add(self.tab_spectra_plot, text="   Spectra Plot   ")

        # 🟢 Tab 2: Data Table
        self.tab_data_table = tk.Frame(self.data_notebook, bg="white")
        self.data_notebook.add(self.tab_data_table, text="   Data Table   ")

        # 🟢 Data editor: editable spreadsheet of the loaded table (ui/data_editor.py)
        self.create_data_editor_subtab(self.data_notebook)

        # 🟢 Tab 3: Summary Stats
        self.tab_summary_stats = tk.Frame(self.data_notebook, bg="white")
        self.data_notebook.add(self.tab_summary_stats, text="   Summary Stats   ")

        # --- Setup Spectra Plot inside Tab 1 ---
        self.plot_canvas_load_data = tk.Frame(self.tab_spectra_plot, bg="white", padx=10, pady=10, bd=2, relief="ridge")
        self.plot_canvas_load_data.pack(fill=tk.BOTH, expand=True)

        self.fig_load_data, self.ax_load_data = plt.subplots(figsize=(8, 10))
        self.ax_load_data.set_xlabel("Wavelength (nm)", fontsize=12, fontweight="bold", color=TEXT_COLOR)
        self.ax_load_data.set_ylabel("Absorbance", fontsize=12, fontweight="bold", color=TEXT_COLOR)
        self.ax_load_data.spines["bottom"].set_color(TEXT_COLOR)
        self.ax_load_data.spines["left"].set_color(TEXT_COLOR)
        self.ax_load_data.grid(True, linestyle="--", alpha=0.5)

        self.toolbar_frame_load_data = tk.Frame(self.plot_canvas_load_data, bg="white")
        self.toolbar_frame_load_data.pack(fill=tk.BOTH, padx=10, pady=5)

        self.canvas_load_data = FigureCanvasTkAgg(self.fig_load_data, master=self.plot_canvas_load_data)
        self.canvas_load_data.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.toolbar_load_data = NavigationToolbar2Tk(self.canvas_load_data, self.toolbar_frame_load_data)
        self.toolbar_load_data.update()
        self.canvas_load_data.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        def _on_mousewheel(event): canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        def _on_linux_scroll(event):
            if event.num == 4: canvas.yview_scroll(-1, "units")
            elif event.num == 5: canvas.yview_scroll(1, "units")

        def bind_mousewheel(event):
            canvas.bind_all("<MouseWheel>", _on_mousewheel)
            canvas.bind_all("<Button-4>", _on_linux_scroll)
            canvas.bind_all("<Button-5>", _on_linux_scroll)

        def unbind_mousewheel(event):
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")

        canvas.bind("<Enter>", bind_mousewheel)
        canvas.bind("<Leave>", unbind_mousewheel)

    def refresh_notebook_tables(self):
        """Manually refreshes the Data Table and Summary Stats tabs
        using the CURRENT input_data and reference_values (i.e. after
        any preprocessing, wavelength cutting, etc.)."""

        # Rebuild self.data from the live working arrays so the tables
        # always reflect the most up-to-date dataset.
        if hasattr(self, "input_data") and self.input_data is not None:
            try:
                # --- Reference columns ---
                num_refs = (self.reference_values.shape[1]
                            if self.reference_values is not None and self.reference_values.ndim > 1
                            else (1 if self.reference_values is not None else 0))
                ref_headers = [f"Reference {i+1}" for i in range(num_refs)]
                ref_df = pd.DataFrame(self.reference_values, columns=ref_headers)

                # --- Spectrum columns (use wavelengths as headers if available) ---
                if self.wavelengths is not None and len(self.wavelengths) == self.input_data.shape[1]:
                    spec_headers = [str(w) for w in self.wavelengths]
                else:
                    spec_headers = [f"Band {i+1}" for i in range(self.input_data.shape[1])]
                spec_df = pd.DataFrame(self.input_data, columns=spec_headers)

                # Combine into a single DataFrame that the table helpers read
                self.data = pd.concat([ref_df, spec_df], axis=1)
            except Exception as e:
                print(f"Warning: could not rebuild data frame – {e}")

        self.populate_data_table()
        self.populate_summary_stats()
        messagebox.showinfo("Success", "Data Table and Summary Stats have been refreshed!")

    def populate_data_table(self):
        """Builds the Data Preview Treeview inside Tab 2."""
        try:
            if not hasattr(self, "data") or self.data is None: return

            # Clear existing data in the tab
            for widget in self.tab_data_table.winfo_children(): widget.destroy()

            container = tk.Frame(self.tab_data_table, bg="#ffffff")
            container.pack(fill="both", expand=True, padx=10, pady=10)

            y_scroll = tk.Scrollbar(container, orient="vertical")
            x_scroll = tk.Scrollbar(container, orient="horizontal")
            tree = ttk.Treeview(container, yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

            y_scroll.config(command=tree.yview)
            x_scroll.config(command=tree.xview)
            y_scroll.pack(side="right", fill="y")
            x_scroll.pack(side="bottom", fill="x")
            tree.pack(fill="both", expand=True)

            if self.toggle_header.get() == "Yes": column_names = list(self.data.columns)
            else: column_names = [f"Col {i+1}" for i in range(self.data.shape[1])]

            columns = [str(i) for i in range(len(column_names))]
            tree["columns"] = columns
            tree["show"] = "headings"

            for i, col_id in enumerate(columns):
                tree.heading(col_id, text=str(column_names[i]))
                tree.column(col_id, width=100, anchor="center")

            for row in self.data.itertuples(index=False):
                tree.insert("", "end", values=list(row))

            tk.Label(
                self.tab_data_table, 
                text=f"Rows: {self.data.shape[0]}   |   Columns: {self.data.shape[1]}",
                bg="white", fg="#2c3e50", font=("Segoe UI", 10, "bold")
            ).pack(pady=5)

        except Exception as e:
            print(f"Error populating Data Table: {e}")

    def populate_summary_stats(self):
        """Builds the Descriptive Statistics Treeview inside Tab 3."""
        try:
            if not hasattr(self, "data") or self.data is None: return

            # Clear existing data in the tab
            for widget in self.tab_summary_stats.winfo_children(): widget.destroy()

            data_df = pd.DataFrame(self.data)
            stats = {
                "Missing Values": data_df.isnull().sum(),
                "Mean": data_df.mean(numeric_only=True),
                "Max": data_df.max(numeric_only=True),
                "Min": data_df.min(numeric_only=True),
                "Median": data_df.median(numeric_only=True),
                "Q1 (25%)": data_df.quantile(0.25, numeric_only=True),
                "Q3 (75%)": data_df.quantile(0.75, numeric_only=True),
                "Range": data_df.max(numeric_only=True) - data_df.min(numeric_only=True),
                "Std Dev": data_df.std(numeric_only=True),
                "Variance": data_df.var(numeric_only=True),
                "RMS": np.sqrt((data_df.select_dtypes(include=[np.number])**2).mean()),
                "Skewness": data_df.skew(numeric_only=True),
                "Kurtosis": data_df.kurt(numeric_only=True),
            }

            stats_df = pd.DataFrame(stats).T
            stats_df.columns = [f"Column {i+1}" for i in range(stats_df.shape[1])]

            tree_frame = tk.Frame(self.tab_summary_stats)
            tree_frame.pack(fill="both", expand=True, padx=10, pady=10)

            v_scrollbar = ttk.Scrollbar(tree_frame, orient="vertical")
            h_scrollbar = ttk.Scrollbar(tree_frame, orient="horizontal")
            
            stats_tree = ttk.Treeview(tree_frame, columns=["Metric"] + list(stats_df.columns), show="headings", yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)

            v_scrollbar.config(command=stats_tree.yview)
            h_scrollbar.config(command=stats_tree.xview)
            v_scrollbar.pack(side="right", fill="y")
            h_scrollbar.pack(side="bottom", fill="x")
            stats_tree.pack(fill="both", expand=True)

            stats_tree.heading("Metric", text="Metric", anchor="w")
            stats_tree.column("Metric", width=150, anchor="w")

            for col in stats_df.columns:
                stats_tree.heading(col, text=col, anchor="center")
                stats_tree.column(col, width=100, anchor="center")

            for index, row in stats_df.iterrows():
                stats_tree.insert("", "end", values=[index] + [f"{val:.4f}" if pd.notnull(val) else "NaN" for val in row])

        except Exception as e:
            print(f"Error populating Summary Stats: {e}")

# Method to load the data
    def import_spectra(self, paths=None, folder=False):
        """Load spectra from any supported format (instrument exports, JCAMP-DX, tables, folders, ZIPs). Column
        fields are filled in automatically; reference values come from the files or from a separate table."""
        try:
            if not paths:
                if folder:
                    d = filedialog.askdirectory(title="Folder of spectra")
                    paths = [d] if d else []
                else:
                    paths = list(filedialog.askopenfilenames(title="Spectra: files of any supported format, or a ZIP",
                                                             filetypes=readers.FILETYPES))
            if not paths:
                return
            s = readers.read(list(paths))
            idcol = next((c for c in (s.meta.columns if s.meta is not None else [])
                          if re.search(r"sample|^id$|name", str(c), re.I)), None)

            def numeric_cols():
                if s.meta is None:
                    return []
                return [c for c in s.meta.columns if c != idcol and pd.api.types.is_numeric_dtype(s.meta[c])
                        and s.meta[c].notna().all()]
            refs = numeric_cols()
            if not refs:
                if messagebox.askyesno("Reference values",
                                       f"{s.n} spectra read, but they have no reference values.\n\nChoose a table of "
                                       "reference values now? Its first column (or a column named Sample/ID/File) "
                                       "must hold the sample or file names."):
                    ref = filedialog.askopenfilename(title="Reference values", filetypes=[
                        ("Tables", "*.xlsx *.xls *.csv *.txt"), ("All files", "*.*")])
                    if ref:
                        readers.merge_references(s, ref)
                        refs = numeric_cols()
            if not refs:
                messagebox.showwarning("Reference values needed",
                                       "Building a model needs at least one reference value per spectrum. Add the "
                                       "values to the file or choose a reference table.")
                return
            names = s.meta[idcol].astype(str).tolist() if idcol is not None else s.names
            real_ids = idcol is not None or readers.has_real_names(s)
            heads = ([readers._fmt_axis(v) for v in s.axis] if s.axis is not None
                     else [f"Point {i + 1}" for i in range(s.X.shape[1])])
            other = [c for c in s.meta.columns if c not in refs and c != idcol]
            frame = pd.concat([pd.DataFrame({"SampleID": names}), s.meta[refs].reset_index(drop=True),
                               s.meta[other].reset_index(drop=True), pd.DataFrame(s.X, columns=heads)], axis=1)
            self.toggle_header.set("Yes")
            self.sample_id_column.set(1 if real_ids else 0)
            self.start_reference_column.set(2)
            self.end_reference_column.set(1 + len(refs))
            self.start_spcetrum_column.set(frame.shape[1] - s.X.shape[1] + 1)
            self.end_spectrum_column.set(frame.shape[1])
            self.wavelengths = s.axis.copy() if s.axis is not None else np.arange(1, s.X.shape[1] + 1, dtype=float)
            src = paths[0] if len(paths) == 1 else f"{len(paths)} sources"
            self.import_notes = s.notes
            self.load_data(frame=frame, source=src)
        except readers.ReadError as e:
            messagebox.showerror("Spectra not read", str(e))
        except Exception as e:                       # noqa: BLE001
            messagebox.showerror("Error", f"Could not import the spectra: {e}")

    def load_data(self, frame=None, source=None):
        try:
            # =====================================================
            # 1️⃣ SAFE INTEGER CONVERSION & VALIDATION
            # =====================================================
            # Force Tkinter inputs to integers to prevent math errors
            try:
                start_spec = int(self.start_spcetrum_column.get())
                end_spec = int(self.end_spectrum_column.get())
                start_ref = int(self.start_reference_column.get())
                end_ref = int(self.end_reference_column.get())
                sid_col = int(self.sample_id_column.get() or 0) if hasattr(self, "sample_id_column") else 0
            except (ValueError, tk.TclError):
                messagebox.showwarning("Warning", "Column numbers must be valid numbers.")
                return

            if start_spec == 0 or end_spec == 0 or start_ref == 0 or end_ref == 0:
                messagebox.showwarning("Warning", "Please fill all required column fields (cannot be 0).")
                return
                
            if start_ref > end_ref:
                messagebox.showwarning("Warning", "Start reference column cannot be greater than end reference column.")
                return
            if start_spec > end_spec:
                messagebox.showwarning("Warning", "Start spectrum column cannot be greater than end spectrum column.")
                return

            # Header selection validation
            if self.toggle_header.get() not in ["Yes", "No"]:
                messagebox.showwarning("Warning", "Please select Header option (Yes / No).")
                return

            # =====================================================
            # 2️⃣ FILE SELECTION
            # =====================================================
            if frame is None:
                self.file_path = filedialog.askopenfilename(
                    title="Load Data",
                    filetypes=[("Excel files", "*.xlsx *.xls"), ("CSV files", "*.csv *.txt")]
                )
                if not self.file_path:
                    return
            else:
                self.file_path = source

# =====================================================
            # 3️⃣ HEADER HANDLING (Bulletproofed)
            # =====================================================
            # Clean the input from the UI just in case it has hidden spaces or formatting
            header_str = str(self.toggle_header.get()).strip().lower()
            header_option = 0 if header_str == "yes" else None

            if frame is not None:
                self.data = frame
            elif self.file_path.lower().endswith((".xlsx", ".xls")):
                self.data = pd.read_excel(self.file_path, header=header_option)
            else:
                self.data = pd.read_csv(self.file_path, header=header_option, sep=None, engine="python")

            # =====================================================
            # 4️⃣ DATA SEPARATION & NUMBER CONVERSION
            # =====================================================
            self.reference_values = self.data.iloc[:, start_ref - 1 : end_ref].values
            self.input_data = self.data.iloc[:, start_spec - 1 : end_spec].values

            # Sample IDs (any text); rows sharing an ID are one physical sample
            self.sample_ids = None
            if sid_col > 0:
                if sid_col > self.data.shape[1]:
                    messagebox.showwarning("Warning", f"Sample ID column {sid_col} does not exist in this file.")
                    return
                col = self.data.iloc[:, sid_col - 1]
                if col.isna().any():
                    messagebox.showwarning("Warning", f"The Sample ID column has {int(col.isna().sum())} empty cell(s). "
                                           "Fill them in or set the column to 0.")
                    return
                self.sample_ids = col.astype(str).str.strip().values

            # FORCE data to be numerical. If it hits text (like 'Reference1'), we catch it cleanly.
            try:
                self.reference_values = self.reference_values.astype(float)
                self.input_data = self.input_data.astype(float)
            except ValueError as ve:
                messagebox.showerror(
                    "Data Format Error", 
                    f"Found text inside the data rows where numbers were expected!\n\n"
                    f"• Did you forget to set the 'Header' option to 'Yes'?\n"
                    f"• Does your Excel file have MORE than one row of text at the top? (If so, delete the extra rows).\n\n"
                    f"Technical detail: {ve}"
                )
                return

            # =====================================================
            # 5️⃣ STORE BACKUP OF ORIGINAL DATA (for Reset button)
            # =====================================================
            self.original_input_data = self.input_data.copy()
            self.original_reference_values = self.reference_values.copy()
            self.original_sample_ids = None if self.sample_ids is None else self.sample_ids.copy()
            self.recipe = pr.new_recipe(self.input_data.shape[1])
            self.raw_spectral_headers = [str(c) for c in self.data.columns[start_spec - 1:end_spec]]
            wl_note = ""
            if frame is None and header_option == 0:
                vals = [readers._axis_value(h) for h in self.raw_spectral_headers]
                if all(v is not None for v in vals) and readers._plausible_axis(vals):
                    self.wavelengths = np.asarray(vals, float)
                    wl_note = f"\nWavelengths taken from the column headers ({vals[0]:g} to {vals[-1]:g})."
            if self.wavelengths is not None:
                self.original_wavelengths = self.wavelengths.copy()
            self.data_status = "RAW"
            if hasattr(self, "editor_reset_from_load"):
                self.editor_reset_from_load(start_ref, end_ref, start_spec, end_spec, sid_col)

            # Update the status display
            if hasattr(self, 'data_status_text'):
                self.data_status_text.config(state="normal")
                self.data_status_text.delete("1.0", "end")
                self.data_status_text.insert("1.0", "RAW")
                self.data_status_text.config(state="disabled", fg="#3c763d")

            # =====================================================
            # 6️⃣ SUCCESS MESSAGE
            # =====================================================
            if self.sample_ids is not None:
                n_samples = len(set(self.sample_ids))
                sid_text = f"\n{n_samples} distinct samples ({len(self.sample_ids)} measurements) from the Sample ID column."
            else:
                sid_text = ("\nNo Sample ID column: measurements with identical reference values will be kept "
                            "together when splitting.")
            if frame is not None:
                wl_note = "\n\n" + "\n".join(getattr(self, "import_notes", [])[-6:])
            messagebox.showinfo("Success", f"Data loaded! \nFound {self.reference_values.shape[1]} Reference column(s) and {self.input_data.shape[1]} Spectral column(s).{sid_text}{wl_note}")

        except Exception as e:

            messagebox.showerror("Error", f"An error occurred while loading data: {e}")
            # You can plot data here if needed, but only if you want to update the plot after loading
            
# Method to load wavelength

    def load_wavelength(self):
        try:
            # Method to load the wavelength
            file_path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx")])
            if file_path:
                df_wave = pd.read_excel(file_path)
                self.wavelengths = df_wave.iloc[:, 0].values
                if hasattr(self, "editor_set_wavelengths"):
                    self.editor_set_wavelengths(self.wavelengths)
                messagebox.showinfo("Success", "Wavelengths successfully loaded.")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

# DEFINE LOAD DATA PLOT
    def plot_data(self, data=None, label=None, plot_source=None, legend_limit=10, target_ax=None):
        try:

            # --- NEW SAFETY CHECK ---
            if self.input_data is None or self.wavelengths is None:
                messagebox.showwarning("Missing Data", "Please load BOTH Data and Wavelengths before plotting.")
                return
            
            if len(self.wavelengths) != self.input_data.shape[1]:
                messagebox.showwarning("Dimension Error", f"Mismatch! You have {self.input_data.shape[1]} spectrum columns but {len(self.wavelengths)} wavelengths.")
                return

            self.ax_load_data.clear()  # Clear previous plots
            self.annotations = []  # Store annotations to manage later

            # Use loaded absorbance data and reference values by default
            input_data = data if data is not None else self.input_data
            reference_values = self.reference_values
            
            self.plotted_lines = []  # Store plotted line objects

            # --- FIX 1: Safely find unique rows and clean up np.float64 types ---
            unique_refs = []
            for ref in reference_values:
                # Convert EVERY item inside the array to a clean Python float/int
                if isinstance(ref, np.ndarray):
                    key = ref.item() if ref.size == 1 else tuple(x.item() for x in ref)
                else:
                    key = ref
                    
                if key not in unique_refs:
                    unique_refs.append(key)
                    
            num_refs = len(unique_refs)
            
            # Colormap assignment
            if num_refs <= 10:
                cmap = plt.get_cmap("tab10")
                colors = [cmap(i) for i in range(num_refs)]
            elif num_refs <= 20:
                cmap = plt.get_cmap("tab20")
                colors = [cmap(i) for i in range(num_refs)]
            else:
                cmap = plt.get_cmap("nipy_spectral")
                colors = [cmap(i / max(1, (num_refs - 1))) for i in range(num_refs)]
                
            # Create a dictionary mapping the reference value to its assigned color
            color_dict = dict(zip(unique_refs, colors))
            seen_labels = set() # To prevent duplicate labels in the legend

            # Plot each row of absorbance data
            for idx, row in enumerate(input_data):
                ref_val = reference_values[idx]
                
                # --- FIX 2: Extract clean numbers for the dictionary key ---
                if isinstance(ref_val, np.ndarray):
                    clean_ref = ref_val.item() if ref_val.size == 1 else tuple(x.item() for x in ref_val)
                else:
                    clean_ref = ref_val

                # --- FIX 3: Format the label beautifully (e.g., "Ref: 5, 5.06" without parentheses) ---
                if isinstance(clean_ref, tuple):
                    formatted_val = ", ".join(str(x) for x in clean_ref)
                else:
                    formatted_val = str(clean_ref)

                plot_label = f'Ref: {formatted_val}'
                assigned_color = color_dict[clean_ref]
                
                # Only add the label to the legend if we haven't seen it yet
                if plot_label not in seen_labels:
                    line, = self.ax_load_data.plot(self.wavelengths, row, label=plot_label, color=assigned_color, picker=5)
                    seen_labels.add(plot_label)
                else:
                    # Plot the line with the same color, but don't add it to the legend again
                    line, = self.ax_load_data.plot(self.wavelengths, row, color=assigned_color, picker=5)
                    
                self.plotted_lines.append((line, plot_label))

            # Set plot labels, title, and grid
            self.ax_load_data.set_xlabel('Wavelength (nm)', color='black', fontweight="bold")
            self.ax_load_data.set_ylabel('Absorbance', color='black', fontweight="bold")
            self.ax_load_data.set_title(f"Absorbance vs Wavelength ({plot_source})" if plot_source else "Absorbance vs Wavelength (RAW)", color='black', fontweight="bold")
            self.ax_load_data.grid(True, linestyle='--', alpha=0.5)

            # Dynamic legend management
            def update_legend(start_idx=0):
                """ Update legend visibility based on scrolling. """
                handles, labels = self.ax_load_data.get_legend_handles_labels()
                end_idx = min(start_idx + legend_limit, len(handles))
                
                if handles: # Only create legend if there are handles to show
                    legend = self.ax_load_data.legend(handles[start_idx:end_idx], labels[start_idx:end_idx], loc='upper left', bbox_to_anchor=(1.02, 1), ncol=1)
                    legend.set_draggable(True)
                    for legend_handle in legend.legend_handles:
                        legend_handle.set_linewidth(2.0)
                        
                self.fig_load_data.subplots_adjust(right=0.8) # Squeeze plot to fit legend outside
                self.canvas_load_data.draw()

            update_legend()  # Initial legend display

            # Scrolling feature for legend
            def on_scroll(event):
                """ Scroll through legend entries. """
                handles, _ = self.ax_load_data.get_legend_handles_labels()
                total_legend_items = len(handles)
                
                if event.button == 'up':
                    self.legend_start_idx = max(self.legend_start_idx - legend_limit, 0)
                elif event.button == 'down':
                    self.legend_start_idx = min(self.legend_start_idx + legend_limit, max(0, total_legend_items - legend_limit))
                update_legend(self.legend_start_idx)

            self.legend_start_idx = 0
            self.canvas_load_data.mpl_connect('scroll_event', on_scroll)

            # Handle right-click to show annotation
            def on_click(event):
                """ Show annotation when right-clicking on a signal. """
                if event.button == 3:  # Right-click
                    min_distance = float('inf')
                    closest_line = None
                    closest_label = None

                    for line, label in self.plotted_lines:
                        x_data, y_data = line.get_xdata(), line.get_ydata()
                        distances = [(x - event.xdata) ** 2 + (y - event.ydata) ** 2 for x, y in zip(x_data, y_data)]
                        if not distances: continue
                        min_dist = min(distances)

                        if min_dist < min_distance:
                            min_distance = min_dist
                            closest_line = line
                            closest_label = label

                    if closest_line:
                        # Remove previous annotation
                        for annotation in self.annotations:
                            annotation.remove()
                        self.annotations.clear()

                        # Add new annotation
                        annotation = self.ax_load_data.annotate(
                            closest_label, 
                            xy=(event.xdata, event.ydata), 
                            xytext=(event.xdata + 10, event.ydata + 0.02),
                            arrowprops=dict(arrowstyle="->", color='red'),
                            fontsize=10, color='red', backgroundcolor='white'
                        )
                        self.annotations.append(annotation)
                        self.canvas_load_data.draw()

            self.canvas_load_data.mpl_connect('button_press_event', on_click)

            # Adjust axes limits safely
            if len(self.wavelengths) > 0 and input_data.size > 0:
                self.ax_load_data.set_xlim([self.wavelengths[0], self.wavelengths[-1]])
                self.ax_load_data.set_ylim([min(input_data.flatten()), max(input_data.flatten())])

            self.canvas_load_data.draw()  # Redraw canvas
        except Exception as e:

            messagebox.showerror("Error", f"An error occurred in plot_data:\n{e}")

    def load_data_selection(self):
        
        try:
            wavelengths = self.wavelengths

            # ✅ Use dynamic ranges from UI
            cut_ranges = [(s.get(), e.get()) for s, e in self.wavelength_ranges]

            resdata = []
            header_waves = []
            index_list = []
            valid_range_found = False

            for start, end in cut_ranges:

                # Skip empty inputs
                if start == 0 or end == 0:
                    continue

                # Ensure correct order of the targets
                if start > end:
                    start, end = end, start

                # ==========================================
                # NEW LOGIC: Find the nearest matching index
                # ==========================================
                start_idx = np.argmin(np.abs(wavelengths - start))
                end_idx = np.argmin(np.abs(wavelengths - end))

                # Since wavelengths might be sorted descending (e.g., 4000 to 400 cm-1),
                # ensure the indices are in the correct order for NumPy slicing.
                if start_idx > end_idx:
                    start_idx, end_idx = end_idx, start_idx

                # Slice spectrum
                sliced = self.input_data[:, start_idx:end_idx + 1]
                resdata.append(sliced)
                index_list.extend(range(start_idx, end_idx + 1))

                # Slice wavelengths
                wave_slice = wavelengths[start_idx:end_idx + 1]
                header_waves.extend(wave_slice.tolist())

                valid_range_found = True

            if valid_range_found and resdata:
                final_data = np.concatenate(resdata, axis=1)

                # Remove duplicate wavelength columns (important!)
                header_waves, unique_idx = np.unique(header_waves, return_index=True)
                final_data = final_data[:, unique_idx]

                df_final = pd.DataFrame(final_data, columns=header_waves)

                # --- FIX: Dynamically handle 1 or multiple reference columns ---
                # Check how many columns we actually have
                num_refs = self.reference_values.shape[1] if self.reference_values.ndim > 1 else 1
                ref_headers = [f"Reference {i+1}" for i in range(num_refs)]
                
                # Create a DataFrame just for the references
                ref_df = pd.DataFrame(self.reference_values, columns=ref_headers)
                
                # Glue the references to the front of the spectral data
                self.final = pd.concat([ref_df, df_final], axis=1)
                # ---------------------------------------------------------------

                # === AUTO-UPDATE: Store cut data for downstream tabs ===
                if getattr(self, "recipe", None) is not None:
                    self.recipe["steps"].append({"op": "select_columns",
                                                 "indices": [int(i) for i in np.asarray(index_list)[unique_idx]]})
                self.input_data = final_data
                self.wavelengths = np.array(header_waves)
                self._update_data_status("Wavelength selection")
                # =======================================================

                messagebox.showinfo("Success", "✅ Data cut successfully with wavelength headers")

            else:
                # --- FIX: Handle multiple references when no cutting ranges exist ---
                num_refs = self.reference_values.shape[1] if self.reference_values.ndim > 1 else 1
                ref_headers = [f"Reference {i+1}" for i in range(num_refs)]
                
                self.final = pd.DataFrame(self.reference_values, columns=ref_headers)
                # --------------------------------------------------------------------

                messagebox.showwarning("Warning", "⚠️ No valid cutting ranges provided.")

        except Exception as e:

            messagebox.showerror("Error", f"An error occurred: {e}")

    def save_wave(self):
        try:
            file_path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
            if file_path:
                df = pd.DataFrame(self.final)
                df.to_excel(file_path, index=False)
                messagebox.showinfo("Success", "File saved successfully.")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

    def reset_to_original_data(self):
        """Resets self.input_data and self.reference_values back to the original loaded data."""
        try:
            if self.original_input_data is None or self.original_reference_values is None:
                messagebox.showwarning("No Backup", "No original data found. Please load data first.")
                return

            self.input_data = self.original_input_data.copy()
            self.reference_values = self.original_reference_values.copy()
            orig_ids = getattr(self, "original_sample_ids", None)
            self.sample_ids = None if orig_ids is None else orig_ids.copy()
            self.recipe = pr.new_recipe(self.input_data.shape[1])
            if self.original_wavelengths is not None:
                self.wavelengths = self.original_wavelengths.copy()
            self.data_status = "RAW"

            # Update the status display
            if hasattr(self, 'data_status_text'):
                self.data_status_text.config(state="normal")
                self.data_status_text.delete("1.0", "end")
                self.data_status_text.insert("1.0", "RAW (Restored)")
                self.data_status_text.config(state="disabled", fg="#3c763d")

            messagebox.showinfo("Reset Complete",
                f"Data restored to original!\n\n"
                f"Spectral columns: {self.input_data.shape[1]}\n"
                f"Reference columns: {self.reference_values.shape[1] if self.reference_values.ndim > 1 else 1}\n"
                f"Samples: {self.input_data.shape[0]}")

        except Exception as e:

            messagebox.showerror("Error", f"Failed to reset data: {e}")

    def _update_data_status(self, step_name):
        """Updates the data status label to reflect what processing has been applied."""
        if self.data_status == "RAW":
            self.data_status = step_name
        else:
            self.data_status = f"{self.data_status} → {step_name}"

        if hasattr(self, 'data_status_text'):
            self.data_status_text.config(state="normal")
            self.data_status_text.delete("1.0", "end")
            self.data_status_text.insert("1.0", self.data_status)
            self.data_status_text.config(state="disabled", fg="#8a6d3b")
            # Auto-scroll to show the latest step
            self.data_status_text.xview_moveto(1.0)

#################################### END OF LOAD DATA TAB #################################################

#################################### PREPROCESSING TAB #################################################
#DEFINE PREPROCESSING TAB FUNCTIONS


