# ui/tabs/model_tab.py
# ═══════════════════════════════════════════════════════════════
# ModelTabMixin: Model tab UI and ALL regression sub-tabs
# (PLS, ANN, KNN, SVM, XGBoost, RF, Decision Tree, Linear Regression)
# Plus universal model save/load and prediction save methods
# ═══════════════════════════════════════════════════════════════

import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import traceback
import threading
import numpy as np
import pandas as pd
import joblib
import pickle
import seaborn as sns
from sklearn.metrics import r2_score, mean_squared_error
from sklearn.model_selection import train_test_split, GridSearchCV, GroupShuffleSplit, cross_val_predict
from sklearn.cross_decomposition import PLSRegression
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import KNeighborsRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.tree import DecisionTreeRegressor
from sklearn.linear_model import LinearRegression
from sklearn.svm import SVR
from sklearn.multioutput import MultiOutputRegressor
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor
from docx import Document
from docx.shared import Inches
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

from config.settings import get_asset_path
from config.license_config import PRODUCT, APP_VERSION
from core import validation as va
from core import processing as pr
from core import model_store
from core.diagnostics import OutlierModel

SPLIT_METHODS = {"Random (by sample)": "random", "Kennard-Stone (by sample)": "kennard_stone"}
SET_PREFIX = "Sample set: "             # test set = a sample set made in the Data editor
ALL_VARIABLES = "All included variables"


class ModelTabMixin:
    """Mixin providing create_model_tab() and all regression model methods."""

    def create_model_tab(self):

        # 🎨 Colors
        BACKGROUND_COLOR = "#f8f9fa"
        FRAME_COLOR = "#dee2e6"
        TAB_COLOR = "#ced4da"
        PLOT_BG = "white"

        # 🔳 Main Frame
        main_frame = tk.Frame(self.tab_model, bg=BACKGROUND_COLOR)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Make main frame fully expandable
        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(0, weight=9, minsize=620)   # Left (minsize: the plot's natural width squeezed it)
        main_frame.grid_columnconfigure(1, weight=1)   # Right

        # ================= LEFT SIDE =================
        left_frame = tk.Frame(main_frame, bg=FRAME_COLOR,
                            padx=10, pady=10,
                            bd=2, relief="ridge")
        left_frame.grid(row=0, column=0, sticky='nsew')

        # Make left_frame expand properly
        left_frame.grid_rowconfigure(0, weight=7)   # Pipeline & Wavelength Config — 70%
        left_frame.grid_rowconfigure(1, weight=0)   # Separator
        left_frame.grid_rowconfigure(2, weight=3)   # Model Tabs — 30%
        left_frame.grid_columnconfigure(0, weight=3)

        # ── Visible partition line ──
        model_separator = tk.Frame(left_frame, bg="#004b87", height=3, cursor="sb_v_double_arrow")
        model_separator.grid(row=1, column=0, sticky='we', padx=5, pady=4)

        # (File info / Pipeline section goes in row=0, set below)
        # (Notebook goes in row=2, set below)

        # =====================================================
        # 📂 FILE INFORMATION FRAME
        # =====================================================
        BG_MAIN = "#f4f6f9"
        TEXT_COLOR = "#2c3e50"

        # =====================================================
        # 📂 FILE INFORMATION FRAME
        # =====================================================
        BG_MAIN = "#f4f6f9"
        TEXT_COLOR = "#2c3e50"

        # ================= SCROLLABLE FILE INFO =================
        file_info_container = tk.Frame(left_frame, bg=BG_MAIN)
        file_info_container.grid(row=0, column=0, sticky="nsew", pady=(0,5))

        canvas_fi = tk.Canvas(file_info_container, bg=BG_MAIN, highlightthickness=0)
        canvas_fi.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar_fi = ttk.Scrollbar(file_info_container, orient="vertical", command=canvas_fi.yview)
        scrollbar_fi.pack(side=tk.RIGHT, fill=tk.Y)

        canvas_fi.configure(yscrollcommand=scrollbar_fi.set)

        # 🔥 Your original frame goes inside canvas
        file_info_frame = tk.LabelFrame(
            canvas_fi,
            text="  ⚙️ Pipeline & Wavelength Config  ",
            bg=BG_MAIN,
            fg=TEXT_COLOR,
            font=("Segoe UI", 11, "bold"),
            padx=10, pady=10,
            bd=1, relief="solid"
        )

        canvas_window_fi = canvas_fi.create_window((0, 0), window=file_info_frame, anchor="nw")

        # Auto scroll region
        def _on_fi_configure(event):
            canvas_fi.configure(scrollregion=canvas_fi.bbox("all"))

        file_info_frame.bind("<Configure>", _on_fi_configure)

        # Match width
        def _resize_fi(event):
            canvas_fi.itemconfig(canvas_window_fi, width=event.width)

        canvas_fi.bind("<Configure>", _resize_fi)

        def _on_mousewheel_fi(event):
            canvas_fi.yview_scroll(int(-1 * (event.delta / 120)), "units")

        def _on_linux_scroll_fi(event):
            if event.num == 4:
                canvas_fi.yview_scroll(-1, "units")
            elif event.num == 5:
                canvas_fi.yview_scroll(1, "units")

        def bind_fi_scroll(event):
            canvas_fi.bind_all("<MouseWheel>", _on_mousewheel_fi)
            canvas_fi.bind_all("<Button-4>", _on_linux_scroll_fi)
            canvas_fi.bind_all("<Button-5>", _on_linux_scroll_fi)

        def unbind_fi_scroll(event):
            canvas_fi.unbind_all("<MouseWheel>")
            canvas_fi.unbind_all("<Button-4>")
            canvas_fi.unbind_all("<Button-5>")

        canvas_fi.bind("<Enter>", bind_fi_scroll)
        canvas_fi.bind("<Leave>", unbind_fi_scroll)

        file_info_frame.grid_columnconfigure(0, weight=1)
        file_info_frame.grid_rowconfigure(0, weight=1)

        pipeline_container_mdl = tk.Frame(file_info_frame, bg="#f4f6f9")
        pipeline_container_mdl.grid(row=0, column=0, sticky="nsew")
        self._build_preprocessing_pipeline_section(pipeline_container_mdl, 'model')

        # 📊 MODEL NOTEBOOK (BOTTOM LEFT)
        # =====================================================
        # ================= SCROLLABLE NOTEBOOK =================
        notebook_container = tk.Frame(left_frame, bg=FRAME_COLOR)
        notebook_container.grid(row=2, column=0, sticky="nsew")

        canvas_nb = tk.Canvas(notebook_container, bg=FRAME_COLOR, highlightthickness=0)
        canvas_nb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar_nb = ttk.Scrollbar(notebook_container, orient="vertical", command=canvas_nb.yview)
        scrollbar_nb.pack(side=tk.RIGHT, fill=tk.Y)

        canvas_nb.configure(yscrollcommand=scrollbar_nb.set)

        # 🔥 Put Notebook inside canvas
        self.tab_model = ttk.Notebook(canvas_nb)

        canvas_window_nb = canvas_nb.create_window((0, 0), window=self.tab_model, anchor="nw")

        # Auto scroll region
        def _on_nb_configure(event):
            canvas_nb.configure(scrollregion=canvas_nb.bbox("all"))

        self.tab_model.bind("<Configure>", _on_nb_configure)

        # Match width
        def _resize_nb(event):
            canvas_nb.itemconfig(canvas_window_nb, width=event.width)

        canvas_nb.bind("<Configure>", _resize_nb)

        def _on_mousewheel_nb(event):
            canvas_nb.yview_scroll(int(-1 * (event.delta / 120)), "units")

        def _on_linux_scroll_nb(event):
            if event.num == 4:
                canvas_nb.yview_scroll(-1, "units")
            elif event.num == 5:
                canvas_nb.yview_scroll(1, "units")

        def bind_nb_scroll(event):
            canvas_nb.bind_all("<MouseWheel>", _on_mousewheel_nb)
            canvas_nb.bind_all("<Button-4>", _on_linux_scroll_nb)
            canvas_nb.bind_all("<Button-5>", _on_linux_scroll_nb)

        def unbind_nb_scroll(event):
            canvas_nb.unbind_all("<MouseWheel>")
            canvas_nb.unbind_all("<Button-4>")
            canvas_nb.unbind_all("<Button-5>")

        canvas_nb.bind("<Enter>", bind_nb_scroll)
        canvas_nb.bind("<Leave>", unbind_nb_scroll)

        # 📂 PLS Subtab
        self.pls_tab = tk.Frame(self.tab_model, bg=TAB_COLOR)
        self.tab_model.add(self.pls_tab, text="📊 PLS")
        self.create_pls_tab()

        # 🔬 ANN Subtab
        self.ann_tab = tk.Frame(self.tab_model, bg=TAB_COLOR)
        self.tab_model.add(self.ann_tab, text="🤖 ANN")
        self.create_ann_tab()

        # 📊 knn Regression Subtab
        self.knn_tab = tk.Frame(self.tab_model, bg=TAB_COLOR)
        self.tab_model.add(self.knn_tab, text="📈 KNN")
        self.create_knn_tab()

        # 📈 SVM Subtab
        self.svm_tab = tk.Frame(self.tab_model, bg=TAB_COLOR)
        self.tab_model.add(self.svm_tab, text="⚙️ SVM")
        self.create_svm_tab()

        # 📂 XGBoost Subtab
        self.xgb_tab = tk.Frame(self.tab_model, bg=TAB_COLOR)
        self.tab_model.add(self.xgb_tab, text="🚀 XGBoost")
        self.create_xgboost_tab()

        # 🌲 Random Forest Subtab
        self.rf_tab = tk.Frame(self.tab_model, bg=TAB_COLOR)
        self.tab_model.add(self.rf_tab, text="🌲 RF")
        self.create_rf_tab()

        # 🔀 Decision Tree Subtab
        self.dt_tab = tk.Frame(self.tab_model, bg=TAB_COLOR)
        self.tab_model.add(self.dt_tab, text="Tree")
        self.create_dt_tab()

        # 🧐 Explainable AI Subtab
        self.linear_regression_tab = tk.Frame(self.tab_model, bg=TAB_COLOR)
        self.tab_model.add(self.linear_regression_tab, text="Linear")
        self.create_linear_regression_tab()   

# =====================================================
        # 📉 RIGHT SIDE — PLOT AREA (MASTERCLASS DESIGN)
        # =====================================================
        
        # 🎨 Modern UI Palette mapping for the plot
        GRAPH_BG = "#F1F5F9"       # Slate 100 (Darker inset for the graph)
        BORDER_COLOR = "#E2E8F0"   # Slate 200
        TEXT_MAIN = "#0F172A"      # Slate 900
        TEXT_MUTED = "#64748B"     # Slate 500

        # 📉 Plot Frame (Right Side) - Removed 3D groove, added flat 1px border
        plot_frame = tk.Frame(main_frame, bg=GRAPH_BG, highlightbackground=BORDER_COLOR, highlightthickness=1)
        plot_frame.grid(row=0, column=1, sticky='nswe', padx=(10, 0)) # Added padding for breathing room

        # Inner canvas frame - Removed sunken relief, matching background
        self.plot_canvas_model = tk.Frame(plot_frame, bg=GRAPH_BG, padx=10, pady=10)
        self.plot_canvas_model.pack(fill=tk.BOTH, expand=True)

        # 📊 Matplotlib Figure Configuration
        self.fig_model, self.ax_model = plt.subplots(figsize=(6, 10), dpi=100)
        self.fig_model.patch.set_facecolor(GRAPH_BG) # Match modern background

        self.ax_model.set_facecolor(GRAPH_BG) # Make plot area match
        self.ax_model.set_xlabel("X-Axis Label", fontsize=10, fontweight="bold", color=TEXT_MUTED)
        self.ax_model.set_ylabel("Y-Axis Label", fontsize=10, fontweight="bold", color=TEXT_MUTED)

        # Clean up axes & add Premium White Gridlines
        self.ax_model.spines["bottom"].set_color(BORDER_COLOR)
        self.ax_model.spines["left"].set_color(BORDER_COLOR)
        self.ax_model.spines["top"].set_visible(False)
        self.ax_model.spines["right"].set_visible(False)
        
        # White grid lines on a light gray background look very sharp!
        self.ax_model.grid(True, linestyle="-", color="#FFFFFF", linewidth=1.5)

        # 📌 Toolbar Frame - Placed at bottom, matching background
        self.toolbar_frame_model = tk.Frame(self.plot_canvas_model, bg=GRAPH_BG)
        self.toolbar_frame_model.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))

        # 🎨 Embed Matplotlib Canvas - Placed at TOP
        self.canvas_model = FigureCanvasTkAgg(self.fig_model, master=self.plot_canvas_model)
        self.canvas_model.draw()
        self.canvas_model.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.toolbar_model = NavigationToolbar2Tk(self.canvas_model, self.toolbar_frame_model)
        self.toolbar_model.update()
        
        # Override toolbar background to match the darker frame
        self.toolbar_model.config(background=GRAPH_BG)
        for button in self.toolbar_model.winfo_children():
            button.config(background=GRAPH_BG)

    ############################################# PLS SUB TAB ###############################################
    def create_pls_tab(self):
        # 🎨 Set background color
        self.pls_tab.configure(bg="#f0f0f0")  # Light gray background

        # 🏗️ Main Frame with Padding & Borders
        button_frame = tk.Frame(self.pls_tab, bg="#e6e6e6", padx=20, pady=20, relief=tk.RIDGE, bd=2)
        button_frame.pack(pady=15, padx=10, fill=tk.BOTH, expand=True)

        # 🏷️ Title Label (Bold & Stylish)
        title_label = tk.Label(button_frame, text="📊 PLS Model Settings", font=("Helvetica", 14, "bold"),
                            bg="#e6e6e6", fg="#333")
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 15))

        #tk.Checkbutton(self.Measuring_tab, text="💾 Save Data", variable=self.toggle_var,
                #onvalue=1, offvalue=0, bg=self.BACKGROUND_COLOR, font=self.FONT).place(relx=0.05, rely=0.8)

        # 🔢 Number of Components
        tk.Label(button_frame, text="⚙ Number of Components:", font=("Arial", 11, "bold"),
                bg="#e6e6e6", fg="#007BFF").grid(row=1, column=0, sticky="w", padx=5, pady=5)
        self.num_components_var = tk.IntVar(value=4)
        tk.Entry(button_frame, textvariable=self.num_components_var, width=7, font=("Arial", 11),
                bd=2, relief=tk.GROOVE).grid(row=1, column=1, padx=5, pady=5)

        # 🔄 Number of KFold
        tk.Label(button_frame, text="📑 Test data size:", font=("Arial", 11, "bold"),
                bg="#e6e6e6", fg="#28A745").grid(row=2, column=0, sticky="w", padx=5, pady=5)
        self.test_data_size_var = tk.DoubleVar(value=0.2)
        tk.Entry(button_frame, textvariable=self.test_data_size_var, width=7, font=("Arial", 11),
                bd=2, relief=tk.GROOVE).grid(row=2, column=1, padx=5, pady=5)

        # Test-set selection, used by every regression model and the classifier
        tk.Label(button_frame, text="🧪 Test set selection:", font=("Arial", 11, "bold"),
                bg="#e6e6e6", fg="#6f42c1").grid(row=6, column=0, sticky="w", padx=5, pady=5)
        self.split_method_var = tk.StringVar(value="Random (by sample)")
        split_box = ttk.Combobox(button_frame, textvariable=self.split_method_var, values=list(SPLIT_METHODS),
                                 state="readonly", width=24)
        split_box.configure(postcommand=lambda: split_box.configure(values=self._split_choices()))
        split_box.grid(row=6, column=1, padx=5, pady=5)
        tk.Label(button_frame, text="Replicate scans of one sample always stay on the same side of the split\n"
                 "and in the same cross-validation fold (set a Sample ID column on the Load Data tab).\n"
                 "Sample sets made in the Data editor can be chosen as the test set.",
                 font=("Arial", 9), bg="#e6e6e6", fg="#555", justify="left").grid(row=7, column=0, columnspan=2, sticky="w", padx=5)

        # Variables: all included ones, or a variable set made in the Data editor (Load data page)
        tk.Label(button_frame, text="Variables:", font=("Arial", 11, "bold"),
                 bg="#e6e6e6", fg="#6f42c1").grid(row=8, column=0, sticky="w", padx=5, pady=5)
        self.variable_set_var = tk.StringVar(value=ALL_VARIABLES)
        var_box = ttk.Combobox(button_frame, textvariable=self.variable_set_var, values=[ALL_VARIABLES],
                               state="readonly", width=24)
        var_box.configure(postcommand=lambda: var_box.configure(values=self._variable_choices()))
        var_box.bind("<<ComboboxSelected>>", lambda e: self._choose_variable_set())
        var_box.grid(row=8, column=1, padx=5, pady=5)

        # 🎨 Stylish Buttons
        def create_stylish_button(text, command, row, column, icon, color, hover_color):
            btn = tk.Button(button_frame, text=f"{icon} {text}", command=command, font=("Arial", 11, "bold"),
                            bg=color, fg="white", width=16, height=1, relief=tk.RAISED, bd=3,
                            activebackground=hover_color, activeforeground="white", cursor="hand2")
            btn.grid(row=row, column=column, padx=7, pady=7)
            return btn

        # 🌈 Buttons with Icons & Colors
        create_stylish_button("Build PLS 100%", self.build_pls_hundrad, 3, 0, "🚀", "#007BFF", "#005A9E")
        create_stylish_button("Build PLS", self.build_pls_model, 3, 1, "🚀", "#28A745", "#1E7E34")
        create_stylish_button("Save Pred", self.save_predicted_values, 4, 0, "📊", "#FFC107", "#D39E00")
        create_stylish_button("Save PLS model", self.save_pls_model, 4, 1, "💾", "#28A745", "#1E7E34")
        create_stylish_button("PLS Test",self.test_universal_model, 5, 1, "🔬", "#DC3545", "#C82333")
        create_stylish_button("Stats", self.statistics, 5, 0, "📉", "#6C757D", "#5A6268")
        
        # 🔄 Centering Columns
        for i in range(2):
            button_frame.columnconfigure(i, weight=1)

    # ═══════════════════════════════════════════════════════════════════════
    # SHARED: sample-grouped splitting, validation reports
    # ═══════════════════════════════════════════════════════════════════════
    def _sample_ids_for(self, X):
        ids = getattr(self, "sample_ids", None)
        if ids is not None and len(ids) == len(X):
            return np.asarray(ids)
        return None

    def _split_method(self):
        var = getattr(self, "split_method_var", None)
        if var is not None and var.get().startswith(SET_PREFIX):
            return var.get()
        return SPLIT_METHODS.get(var.get(), "random") if var is not None else "random"

    def _split_choices(self):
        names = self.editor_sample_set_names() if hasattr(self, "editor_sample_set_names") else []
        choices = list(SPLIT_METHODS) + [SET_PREFIX + n for n in names]
        if self.split_method_var.get() not in choices:
            self.split_method_var.set("Random (by sample)")
        return choices

    def _variable_choices(self):
        names = self.editor_variable_set_names() if hasattr(self, "editor_variable_set_names") else []
        in_use = self.editor_variable_set_in_use() if hasattr(self, "editor_variable_set_in_use") else None
        self.variable_set_var.set(in_use or ALL_VARIABLES)
        return [ALL_VARIABLES] + names

    def _choose_variable_set(self):
        """Model on a variable set from the Data editor: the working data is rebuilt with those variables only."""
        choice = self.variable_set_var.get()
        name = None if choice == ALL_VARIABLES else choice
        if not hasattr(self, "editor_use_variable_set") or not self.editor_use_variable_set(name):
            in_use = self.editor_variable_set_in_use() if hasattr(self, "editor_variable_set_in_use") else None
            self.variable_set_var.set(in_use or ALL_VARIABLES)
            if getattr(self, "data_editor", None) is None:
                messagebox.showinfo("Variables", "Variable sets are made in the Data editor on the Load data page. "
                                    "Load data first.")
            return
        n = self.input_data.shape[1] if self.input_data is not None else 0
        messagebox.showinfo("Variables", f"Models now use {n} variable(s): {choice}.\n\nThe working data was rebuilt "
                            "from the raw values; apply any preprocessing again before building the model.")

    def _set_split(self, name, X, groups):
        """(train, test) row indices with a Data editor sample set as the test set. Replicates of a sample in the
        set go with it, so no sample is on both sides."""
        from core.data_editor import EditError
        try:
            mask = self.editor_test_mask(name, len(X))
        except (EditError, AttributeError) as e:
            raise ValueError(str(e) or "Sample sets need the Data editor.")
        test_groups = set(groups[mask].tolist())
        te_mask = np.isin(groups, list(test_groups))
        te, tr = np.where(te_mask)[0], np.where(~te_mask)[0]
        if len(te) == 0:
            raise ValueError(f"No included sample is in the set \u201c{name}\u201d.")
        if len(tr) < 2:
            raise ValueError(f"The set \u201c{name}\u201d leaves fewer than 2 samples to calibrate on.")
        return tr, te

    def _split_for(self, key, X, y, test_size=0.2, fallback="reference"):
        """Calibration/test split that keeps replicate scans of one sample together.

        Remembers the split under `key` (the model name used when saving) so the saved model can carry
        its test-set results and T²/Q limits. fallback="rows" (classification): without a Sample ID
        column each measurement is its own sample, since grouping by label would put whole classes in
        the test set.
        """
        X = np.asarray(X)
        y = np.asarray(y)
        ids = self._sample_ids_for(X)
        if ids is None and fallback == "rows":
            groups = np.arange(len(X))
            basis = "none: each measurement treated as a separate sample (add a Sample ID column if you have replicate scans)"
        else:
            groups, basis = va.make_groups(ids, y)
        method = self._split_method()
        if method.startswith(SET_PREFIX):
            tr, te = self._set_split(method[len(SET_PREFIX):], X, groups)
            basis += f"; test set: Data editor sample set \u201c{method[len(SET_PREFIX):]}\u201d"
        else:
            tr, te = va.split(X, groups, float(test_size), method)
        folds = va.group_cv(groups[tr], 5)
        if not hasattr(self, "_splits"):
            self._splits = {}
        self._splits[key] = dict(
            basis=basis, method=method, cv=folds, groups_train=groups[tr],
            X_train=X[tr], X_test=X[te], y_train=y[tr], y_test=y[te],
            ids_train=None if ids is None else ids[tr], ids_test=None if ids is None else ids[te],
            recipe=_copy_recipe(getattr(self, "recipe", None), X.shape[1]))
        return X[tr], X[te], y[tr], y[te]

    def _show_report(self, title, text, pdf_title=None):
        """Scrollable report window with Save as PDF."""
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry("760x620")
        frame = tk.Frame(win)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        sb = ttk.Scrollbar(frame)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        txt = tk.Text(frame, wrap="word", font=("Consolas", 10), yscrollcommand=sb.set, bg="#ffffff", fg="#111111")
        txt.pack(fill=tk.BOTH, expand=True)
        sb.config(command=txt.yview)
        txt.insert("1.0", text)
        txt.config(state="disabled")
        bar = tk.Frame(win)
        bar.pack(fill=tk.X, padx=10, pady=(0, 10))
        ttk.Button(bar, text="Save as PDF…", command=lambda: self._save_report_pdf(pdf_title or title, text)).pack(side=tk.LEFT)
        ttk.Button(bar, text="Close", command=win.destroy).pack(side=tk.RIGHT)
        self.last_report_window = win
        return win

    def _save_report_pdf(self, title, text):
        path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")],
                                            title="Save Validation Report PDF")
        if not path:
            return
        write_report_pdf(path, title, text)
        messagebox.showinfo("Saved", f"Report saved to {path}")

    def build_pls_model(self):
        """PLS with sample-grouped test split and CV; validation statistics as defined in core/validation.py."""
        from sklearn.pipeline import make_pipeline

        if self.data is None or self.input_data is None:
            messagebox.showwarning("Warning", "No data loaded.")
            return
        try:
            max_components = int(self.num_components_var.get())
            if max_components <= 0:
                messagebox.showerror("Error", "Maximum number of components must be positive.")
                return
            X, y = self.input_data, self.reference_values
            X_train, X_test, self.y_train, self.y_test = self._split_for("PLS", X, y, self.test_data_size_var.get())
            split = self._splits["PLS"]
            folds = split["cv"]
            max_components = max(1, min(max_components, X_train.shape[1], min(len(tr) for tr, _ in folds) - 1))

            # Choose the number of components by grouped CV on the calibration set (scaling refitted per fold)
            grid = GridSearchCV(make_pipeline(StandardScaler(), PLSRegression()),
                                {"plsregression__n_components": range(1, max_components + 1)},
                                cv=folds, scoring="neg_root_mean_squared_error")
            grid.fit(X_train, self.y_train)
            optimum = grid.best_params_["plsregression__n_components"]
            rmsecv_curve = -grid.cv_results_["mean_test_score"]

            self.scaler_pls = StandardScaler().fit(X_train)
            X_train_scaled = self.scaler_pls.transform(X_train)
            X_test_scaled = self.scaler_pls.transform(X_test)
            self.model_pls = PLSRegression(n_components=optimum).fit(X_train_scaled, self.y_train)

            squeeze = lambda a: a.ravel() if a.ndim == 2 and a.shape[1] == 1 else a
            self.y_train_pred_final = squeeze(self.model_pls.predict(X_train_scaled))
            self.y_test_pred = squeeze(self.model_pls.predict(X_test_scaled))
            self.y_cv_pred = squeeze(cross_val_predict(make_pipeline(StandardScaler(), PLSRegression(optimum)),
                                                       X_train, self.y_train, cv=folds))

            cal = va.regression_report(self.y_train, self.y_train_pred_final, split["ids_train"])
            cv = va.regression_report(self.y_train, self.y_cv_pred, split["ids_train"])
            test = va.regression_report(self.y_test, self.y_test_pred, split["ids_test"])
            if not hasattr(self, "validation_results"):
                self.validation_results = {}
            self.validation_results["PLS"] = dict(calibration=cal, cross_validation=cv, test=test,
                                                  grouping=split["basis"], split_method=split["method"],
                                                  components=int(optimum), rmsecv_curve=rmsecv_curve.tolist())

            # CV curve
            self.ax_model.clear()
            self.ax_model.plot(range(1, max_components + 1), rmsecv_curve, marker='o', linestyle='-', color='b')
            self.ax_model.axvline(x=optimum, color='r', linestyle='--', label=f'Chosen: {optimum}')
            self.ax_model.grid(True)
            self.ax_model.set_xlabel('Number of PLS components')
            self.ax_model.set_ylabel('RMSECV (grouped by sample)')
            self.ax_model.set_title('RMSECV vs. number of PLS components')
            self.ax_model.legend()
            self.canvas_model.draw()

            # Predicted vs reference for the test set
            fig, ax = plt.subplots()
            yt, yp = np.asarray(self.y_test, float), np.asarray(self.y_test_pred, float)
            yt2, yp2 = yt.reshape(len(yt), -1), yp.reshape(len(yp), -1)
            for j in range(yt2.shape[1]):
                ax.scatter(yt2[:, j], yp2[:, j], label=f'Target {j + 1}' if yt2.shape[1] > 1 else 'Test samples')
            lo, hi = float(yt2.min()), float(yt2.max())
            ax.plot([lo, hi], [lo, hi], 'r--', label='Ideal')
            ax.set_xlabel('Reference value')
            ax.set_ylabel('Predicted value')
            ax.set_title('Predicted vs reference (independent test set)')
            ax.legend()
            ax.grid(True)
            fig.show()

            text = self._pls_summary(optimum, split, cal, cv, test)
            self._show_report("PLS model built", text, "PLS Model Validation Report")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred: {e}")

    def _pls_summary(self, optimum, split, cal, cv, test, title_test="Independent test set"):
        def fmt(r):
            return "  ".join(f"R² {x['r2']:.4f}" for x in r), "  ".join(f"{x['rmsep']:.4f}" for x in r)
        method = {v: k for k, v in SPLIT_METHODS.items()}.get(split["method"], split["method"])
        lines = [f"{PRODUCT} {APP_VERSION}: PLS regression",
                 f"Preprocessing applied: {pr.describe(split['recipe'])}",
                 f"Components (chosen by grouped {len(split['cv'])}-fold CV): {optimum}",
                 f"Test set selection: {method}; samples kept together by: {split['basis']}",
                 "",
                 "Calibration:      %s   RMSEC  %s" % fmt(cal),
                 "Cross-validation: %s   RMSECV %s" % fmt(cv)]
        if test is not None:
            lines += ["", va.format_regression(test, title_test, None)]
        return "\n".join(lines)

    def build_pls_hundrad(self):
        """PLS on 100 % of the data: components chosen by grouped CV, results are cross-validated (no test set)."""
        from sklearn.pipeline import make_pipeline

        if self.data is None or self.input_data is None:
            messagebox.showwarning("Warning", "No data loaded.")
            return
        try:
            max_components = int(self.num_components_var.get())
            if max_components <= 0:
                messagebox.showerror("Error", "Component number must be positive.")
                return
            X, y = np.asarray(self.input_data), np.asarray(self.reference_values)
            ids = self._sample_ids_for(X)
            groups, basis = va.make_groups(ids, y)
            folds = va.group_cv(groups, 5)
            max_components = max(1, min(max_components, X.shape[1], min(len(tr) for tr, _ in folds) - 1))
            grid = GridSearchCV(make_pipeline(StandardScaler(), PLSRegression()),
                                {"plsregression__n_components": range(1, max_components + 1)},
                                cv=folds, scoring="neg_root_mean_squared_error")
            grid.fit(X, y)
            optimum = grid.best_params_["plsregression__n_components"]
            rmsecv_curve = -grid.cv_results_["mean_test_score"]

            self.scaler_pls = StandardScaler().fit(X)
            Xs = self.scaler_pls.transform(X)
            self.model_pls = PLSRegression(n_components=optimum).fit(Xs, y)
            squeeze = lambda a: a.ravel() if a.ndim == 2 and a.shape[1] == 1 else a
            self.y_train, self.y_train_pred_final = y, squeeze(self.model_pls.predict(Xs))
            self.y_cv_pred = squeeze(cross_val_predict(make_pipeline(StandardScaler(), PLSRegression(optimum)), X, y, cv=folds))
            for attr in ("y_test", "y_test_pred"):
                if hasattr(self, attr):
                    delattr(self, attr)

            if not hasattr(self, "_splits"):
                self._splits = {}
            self._splits["PLS"] = dict(basis=basis, method="none (all data used for calibration)", cv=folds,
                                       groups_train=groups, X_train=X, X_test=None, y_train=y, y_test=None,
                                       ids_train=ids, ids_test=None, recipe=_copy_recipe(getattr(self, "recipe", None), X.shape[1]))
            cal = va.regression_report(y, self.y_train_pred_final, ids)
            cv = va.regression_report(y, self.y_cv_pred, ids)
            if not hasattr(self, "validation_results"):
                self.validation_results = {}
            self.validation_results["PLS"] = dict(calibration=cal, cross_validation=cv, test=None, grouping=basis,
                                                  split_method="none", components=int(optimum),
                                                  rmsecv_curve=rmsecv_curve.tolist())

            self.ax_model.clear()
            self.ax_model.plot(range(1, max_components + 1), rmsecv_curve, marker='o', label='RMSECV')
            self.ax_model.axvline(x=optimum, color='r', linestyle='--', label=f'Chosen: {optimum}')
            self.ax_model.set_xlabel("PLS Components")
            self.ax_model.set_ylabel("RMSECV (grouped by sample)")
            self.ax_model.set_title("Component selection by grouped cross-validation")
            self.ax_model.legend()
            self.canvas_model.draw()

            text = self._pls_summary(optimum, self._splits["PLS"], cal, cv, None)
            text += "\n\n" + va.format_regression(cv, "Cross-validated predictions (all data)", None)
            text += ("\n\nAll data was used for calibration, so there is no independent test set. Validate the "
                     "model with new samples using PLS Test before routine use.")
            self._show_report("PLS model built (100 % of data)", text, "PLS Model Report (cross-validated)")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", str(e))

    # ═══════════════════════════════════════════════════════════════════════
    # UNIVERSAL SAVE MODEL
    # ═══════════════════════════════════════════════════════════════════════
    def _save_model_universal(self, model, scaler, model_name, prefix='model', extra_fields=None):
        """Save any trained model as a data-only .sfmodel file (core/model_store.py).

        The file carries the processing actually applied to the training spectra (so predictions replay
        it exactly), the test-set or cross-validation results, and T²/Q limits used to flag new spectra
        that fall outside the calibration.
        """
        try:
            extra_fields = dict(extra_fields or {})
            label_encoder = extra_fields.pop("label_encoder", None)
            extra_fields.pop("pca_model", None)
            task = "classification" if prefix == "clf" or extra_fields.get("task_type") == "Classification" else "regression"
            split = getattr(self, "_splits", {}).get(model_name)

            X_all = np.asarray(self.input_data, dtype=float)
            if split is not None and split["X_train"].shape[1] != X_all.shape[1]:
                split = None   # data changed since training
            recipe = split["recipe"] if split is not None else _copy_recipe(getattr(self, "recipe", None), X_all.shape[1])
            if not recipe.get("complete", True):
                if not messagebox.askyesno(
                        "Preprocessing not recorded",
                        "Part of the preprocessing applied to this data could not be recorded, so the saved model "
                        "cannot process raw spectra by itself.\n\nSave anyway?"):
                    return

            # The Model tab's preprocessing panel is not applied during training; warn if it disagrees
            vn_method = 'preprocess_method' if prefix == 'model' else 'prep_method_clf'
            panel = getattr(self, vn_method, None)
            panel_txt = panel.get() if panel is not None else "None"
            if panel_txt and panel_txt != "None":
                recorded = [pr.LABELS.get(s["op"]) for s in recipe["steps"] if s["op"] != "select_columns"]
                messagebox.showinfo(
                    "Preprocessing saved with the model",
                    f"The model is saved with the preprocessing actually applied to the training data:\n\n"
                    f"{pr.describe(recipe)}\n\nThe pipeline set in this tab's preprocessing panel ({panel_txt}) "
                    f"is not applied during training, so it is not used." if recorded else
                    f"No preprocessing was applied to the training data, so none is saved with the model.\n\n"
                    f"The pipeline set in this tab's preprocessing panel ({panel_txt}) is not applied during "
                    f"training. Apply preprocessing on the Preprocessing tab before building the model.")

            network = model_store._keras_network(model)
            predictor = model_store.KerasPredictor(network) if network is not None else model

            def to_model_space(X):
                return scaler.transform(X) if scaler is not None else np.asarray(X, dtype=float)

            # T²/Q limits from the calibration spectra as the model sees them
            X_cal = split["X_train"] if split is not None else X_all
            n_comp = getattr(model, "n_components", None) if model_name == "PLS" else None
            outlier = OutlierModel.fit(to_model_space(X_cal), n_components=n_comp)

            # Validation results to store with the model
            validation = {"grouping": split["basis"] if split else None,
                          "split_method": split["method"] if split else None}
            if split is not None and split.get("X_test") is not None and len(split["X_test"]):
                pred = np.asarray(predictor.predict(to_model_space(split["X_test"])))
                if task == "regression":
                    validation["test"] = va.regression_report(split["y_test"], pred, split["ids_test"])
                else:
                    if label_encoder is not None and hasattr(label_encoder, "inverse_transform") and pred.ndim == 1:
                        pred = label_encoder.inverse_transform(pred.astype(int))
                    yt = np.asarray(split["y_test"])
                    if yt.ndim == 1 or yt.shape[1] == 1:
                        validation["test"] = va.classification_report(yt.ravel(), pred.ravel())
            elif split is not None and split.get("cv_report") is not None:
                validation["cross_validation"] = split["cv_report"]
            res = getattr(self, "validation_results", {}).get(model_name)
            if res:
                validation.update({k: v for k, v in res.items() if k in ("calibration", "cross_validation", "components")})

            file_path = filedialog.asksaveasfilename(
                defaultextension=model_store.EXTENSION,
                filetypes=[("SpectraFind model", "*" + model_store.EXTENSION)],
                title=f"Save {model_name} Model")
            if not file_path:
                return
            if not file_path.lower().endswith(model_store.EXTENSION):
                file_path += model_store.EXTENSION

            y_all = np.asarray(self.reference_values)
            n_targets = y_all.shape[1] if y_all.ndim > 1 else 1
            model_store.save(
                file_path, model=model, scaler=scaler, label_encoder=label_encoder, model_name=model_name, task=task,
                recipe=recipe, outlier_model=outlier, validation=validation,
                targets=[f"Reference {i + 1}" for i in range(n_targets)],
                training_X=X_all, training_y=y_all if task == "regression" else None,
                software=f"{PRODUCT} {APP_VERSION}",
                extra={**extra_fields, "raw_wavelengths": _wavelength_list(getattr(self, "original_wavelengths", None)),
                       "raw_spectral_headers": getattr(self, "raw_spectral_headers", None)})

            summary = [f"{model_name} model saved.", "", f"Preprocessing: {pr.describe(recipe)}",
                       f"Raw spectral columns expected: {recipe['input_columns']}",
                       f"Out-of-model check: T²/Q with {outlier.n_components} components (95 % limits)"]
            t = validation.get("test")
            if t and task == "regression":
                summary.append("Test set: " + "; ".join(f"RMSEP {r['rmsep']:.4f}, R² {r['r2']:.4f}" for r in t))
            elif t:
                summary.append(f"Test set accuracy: {t['accuracy'] * 100:.2f} %")
            elif validation.get("cross_validation"):
                summary.append("Cross-validation: " + "; ".join(f"RMSECV {r['rmsep']:.4f}" for r in validation["cross_validation"]))
            messagebox.showinfo("Success", "\n".join(summary))

        except model_store.ModelFileError as e:
            messagebox.showerror("Error", str(e))
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred while saving:\n{e}")

    def save_pls_model(self):
        if getattr(self, 'model_pls', None) is None or getattr(self, 'scaler_pls', None) is None:
            messagebox.showwarning("Warning", "No PLS model and/or scaler available to save.")
            return
        self._save_model_universal(
            model=self.model_pls,
            scaler=self.scaler_pls,
            model_name="PLS",
            prefix='model',
            extra_fields={
                "components": self.model_pls.n_components,
                "pca_model": getattr(self, 'pca_model_pls', None),
            }
        )

    def save_predicted_values(self):

        try:
            if hasattr(self, 'y_train_pred_final') and hasattr(self, 'y_test_pred'):
                
                # ==========================================
                # 1. SAVE TRAIN DATA
                # ==========================================
                messagebox.showinfo("Success", "Save the train data predict file")
                file_path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")], title="Save Train Predictions")
                
                if file_path:
                    # Safely convert to 2D (Handles both 1-column and 2-column reference data)
                    y_train_2d = self.y_train.reshape(-1, 1) if self.y_train.ndim == 1 else self.y_train
                    y_train_pred_2d = self.y_train_pred_final.reshape(-1, 1) if self.y_train_pred_final.ndim == 1 else self.y_train_pred_final
                    
                    train_dict = {}
                    num_refs = y_train_2d.shape[1]
                    
                    # Dynamically create columns based on how many references exist
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        train_dict[f"Train Reference Value{col_suffix}"] = y_train_2d[:, i]
                        train_dict[f"Train Predicted Value{col_suffix}"] = y_train_pred_2d[:, i]

                    # Combine and Save
                    data_to_save = pd.DataFrame(train_dict)
                    data_to_save.to_excel(file_path, index=False)
                    messagebox.showinfo("Success", "Train data predicted values successfully saved.")

                # ==========================================
                # 2. SAVE TEST DATA
                # ==========================================
                messagebox.showinfo("Success", "Save the test data predict file")
                file_path1 = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")], title="Save Test Predictions")
                
                if file_path1:
                    # Safely convert to 2D
                    y_test_2d = self.y_test.reshape(-1, 1) if self.y_test.ndim == 1 else self.y_test
                    y_test_pred_2d = self.y_test_pred.reshape(-1, 1) if self.y_test_pred.ndim == 1 else self.y_test_pred
                    
                    test_dict = {}
                    num_refs = y_test_2d.shape[1]
                    
                    # Dynamically create columns based on how many references exist
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        test_dict[f"Test Reference Value{col_suffix}"] = y_test_2d[:, i]
                        test_dict[f"Test Predicted Value{col_suffix}"] = y_test_pred_2d[:, i]

                    # Combine and Save
                    data_to_save_test = pd.DataFrame(test_dict)
                    data_to_save_test.to_excel(file_path1, index=False)
                    messagebox.showinfo("Success", "Test data predicted values successfully saved.")

            else:
                messagebox.showwarning("Warning", "No predicted data available to save.")
                
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred: {e}")
            print(f"Error details: {e}")

    def statistics(self):
        """Word report of the last PLS model: calibration, grouped CV and test-set statistics, plus plots."""
        try:
            res = getattr(self, "validation_results", {}).get("PLS")
            if res is None or getattr(self, "model_pls", None) is None:
                messagebox.showwarning("Warning", "Build a PLS model first.")
                return
            save_path = filedialog.asksaveasfilename(defaultextension=".docx", filetypes=[("Word documents", "*.docx")],
                                                     title="Save PLS statistics report")
            if not save_path:
                return

            sets = [("Calibration", res["calibration"], "RMSEC"), ("Cross-validation", res["cross_validation"], "RMSECV")]
            if res.get("test"):
                sets.append(("Test set", res["test"], "RMSEP"))
            pred_sets = [np.asarray(self.y_train_pred_final), np.asarray(self.y_cv_pred)] + (
                [np.asarray(self.y_test_pred)] if res.get("test") else [])

            def fmt(v, d=4):
                return "—" if v is None else f"{v:.{d}f}"

            doc = Document()
            try:
                doc.add_picture(get_asset_path("LOGO.png"), width=Inches(1.5))
            except Exception:
                pass
            doc.add_heading('PLS Model Statistics', level=1)
            split = getattr(self, "_splits", {}).get("PLS", {})
            doc.add_paragraph(f"{PRODUCT} {APP_VERSION}. Components: {res['components']}. "
                              f"Preprocessing: {pr.describe(split.get('recipe') or {})}. "
                              f"Samples kept together by: {res['grouping']}.")
            n_targets = len(res["calibration"])
            for j in range(n_targets):
                if n_targets > 1:
                    doc.add_heading(f"Target {j + 1}", level=2)
                table = doc.add_table(rows=1, cols=1 + len(sets))
                table.style = "Table Grid"
                table.rows[0].cells[0].text = "Statistic"
                for k, (name, _, _) in enumerate(sets):
                    table.rows[0].cells[k + 1].text = name
                rows = [
                    ("Measurements", lambda r, p: str(r["n"])),
                    ("Distinct samples", lambda r, p: str(r["n_samples"]) if r.get("n_samples") else "—"),
                    ("R²", lambda r, p: fmt(r["r2"])),
                    ("RMSE (RMSEC / RMSECV / RMSEP)", lambda r, p: fmt(r["rmsep"])),
                    ("SEP (bias-corrected)", lambda r, p: fmt(r["sep"])),
                    ("Bias", lambda r, p: fmt(r["bias"])),
                    ("Bias significant (t-test, 95 %)", lambda r, p: ("yes" if r["bias_significant"] else "no") if "bias_t" in r else "—"),
                    ("Slope (pred. vs ref.)", lambda r, p: fmt(r.get("slope"))),
                    ("Intercept", lambda r, p: fmt(r.get("intercept"))),
                    ("Mean predicted", lambda r, p: fmt(float(np.mean(p)))),
                    ("SD of predicted", lambda r, p: fmt(float(np.std(p, ddof=1)))),
                    ("Repeatability SD (replicates)", lambda r, p: fmt(r.get("repeat_sd"))),
                ]
                for label, fn in rows:
                    cells = table.add_row().cells
                    cells[0].text = label
                    for k, (_, rep, _) in enumerate(sets):
                        p = pred_sets[k].reshape(len(pred_sets[k]), -1)[:, j]
                        cells[k + 1].text = fn(rep[j], p)
            doc.add_paragraph("Cross-validation and test set keep all measurements of a sample together. "
                              "Specificity, intermediate precision and robustness are not assessed by this report.")
            doc.save(save_path)

            coef_path = os.path.splitext(save_path)[0] + "_coefficients.xlsx"
            pd.DataFrame(np.asarray(self.model_pls.coef_).reshape(-1, n_targets) if np.asarray(self.model_pls.coef_).size else [],
                         columns=[f"Coefficient {j + 1}" for j in range(n_targets)] if n_targets > 1 else ["Coefficient"]
                         ).to_excel(coef_path, index=False)

            fig, axes = plt.subplots(1, len(sets), figsize=(5 * len(sets), 5), num="PLS Model Statistics")
            axes = np.atleast_1d(axes)
            refs = [np.asarray(self.y_train), np.asarray(self.y_train)] + ([np.asarray(self.y_test)] if res.get("test") else [])
            for ax, (name, _, _), yr, yp in zip(axes, sets, refs, pred_sets):
                yr2, yp2 = yr.reshape(len(yr), -1), yp.reshape(len(yp), -1)
                ax.scatter(yr2[:, 0], yp2[:, 0], alpha=0.7)
                lo, hi = float(yr2.min()), float(yr2.max())
                ax.plot([lo, hi], [lo, hi], 'k--', lw=2)
                ax.set_xlabel('Reference')
                ax.set_ylabel('Predicted')
                ax.set_title(name)
            fig.tight_layout()
            fig.show()
            messagebox.showinfo("Saved", f"Statistics saved to\n{save_path}\n\nCoefficients saved to\n{coef_path}")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred: {e}")

    ############################################ END OF PLS SUB TAB ###############################################

############################################ ANN SUB TAB ###############################################
    def create_ann_tab(self):
        # 🎨 Main Frame with Padding and Background Color
        button_frame = tk.Frame(self.ann_tab, bg="#F0F0F0", padx=20, pady=20)
        button_frame.pack(fill=tk.BOTH, expand=True)

        # 🏗️ Configure columns for responsiveness
        for i in range(6):
            button_frame.columnconfigure(i, weight=1)

        # 🎯 Hyperparameter Frame (Fancy Look)
        hyper_frame = tk.LabelFrame(
            button_frame, text="🔧 Hyperparameters (Use commas for Grid Search)", bg="#FFFFFF", fg="#333",
            padx=15, pady=10, font=("Arial", 12, "bold"), bd=3, relief="ridge"
        )
        hyper_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        # 📊 Variables (Accepting comma-separated values for GridSearchCV)
        self.epochs_var = tk.StringVar(value="50, 100")
        self.learning_rate_var = tk.StringVar(value="0.01, 0.001")
        self.dropout_var = tk.StringVar(value="0.1, 0.2")
        self.hidden_layers_var = tk.StringVar(value="1, 2")
        self.layer_sizes_var = tk.StringVar(value="32, 64")
        self.batch_norm_var = tk.BooleanVar(value=True)

        # 🔘 Activation Function Checkboxes
        self.act_relu_var = tk.BooleanVar(value=True)
        self.act_tanh_var = tk.BooleanVar(value=False)
        self.act_sigmoid_var = tk.BooleanVar(value=False)
        self.act_linear_var = tk.BooleanVar(value=False)

        # 🔀 Configure columns for hyper_frame
        for i in range(6):
            hyper_frame.columnconfigure(i, weight=1)

        # 🎭 Labels & Inputs
        def create_label(text, row, column, color):
            tk.Label(hyper_frame, text=text, bg="#FFFFFF", fg=color, font=("Arial", 10, "bold")).grid(row=row, column=column, padx=8, pady=4, sticky="w")

        def create_entry(variable, row, column):
            tk.Entry(hyper_frame, textvariable=variable, width=12, font=("Arial", 10), bd=2, relief="solid").grid(row=row, column=column, padx=8, pady=4, sticky="w")

        # Row 0: Basic Params
        create_label("📈 Epochs:", 0, 0, "#007BFF")
        create_entry(self.epochs_var, 0, 1)

        create_label("📉 Learning Rate:", 0, 2, "#28A745")
        create_entry(self.learning_rate_var, 0, 3)

        create_label("⚖ Dropout Rate:", 0, 4, "#FFC107")
        create_entry(self.dropout_var, 0, 5)

        # Row 1: Network Architecture Params
        create_label("🏢 Hidden Layers:", 1, 0, "#6F42C1")
        create_entry(self.hidden_layers_var, 1, 1)

        create_label("📏 Layer Sizes:", 1, 2, "#E83E8C")
        create_entry(self.layer_sizes_var, 1, 3)

        # Row 2: Activation Functions Checkboxes
        create_label("⚡ Activations:", 2, 0, "#FD7E14")
        act_frame = tk.Frame(hyper_frame, bg="#FFFFFF")
        act_frame.grid(row=2, column=1, columnspan=5, sticky="w", pady=4)
        
        tk.Checkbutton(act_frame, text="ReLU", variable=self.act_relu_var, bg="#FFFFFF", font=("Arial", 9)).pack(side="left", padx=5)
        tk.Checkbutton(act_frame, text="Tanh", variable=self.act_tanh_var, bg="#FFFFFF", font=("Arial", 9)).pack(side="left", padx=5)
        tk.Checkbutton(act_frame, text="Sigmoid", variable=self.act_sigmoid_var, bg="#FFFFFF", font=("Arial", 9)).pack(side="left", padx=5)
        tk.Checkbutton(act_frame, text="Linear", variable=self.act_linear_var, bg="#FFFFFF", font=("Arial", 9)).pack(side="left", padx=5)

        # Row 3: Batch Normalization Checkbox
        tk.Checkbutton(
            hyper_frame, text="✔ Enable Batch Normalization", variable=self.batch_norm_var,
            bg="#FFFFFF", font=("Arial", 10, "bold"), activebackground="#E6E6E6", fg="#DC3545"
        ).grid(row=3, column=0, columnspan=6, pady=8, sticky="w")

        # Row 4: Log Display
        self.log_text = tk.Text(
            hyper_frame, height=10, width=70, bg="#FAFAFA", fg="#222",
            font=("Courier", 10), bd=2, relief="solid", wrap="word"
        )
        self.log_text.grid(row=4, column=0, columnspan=6, pady=12, sticky="ew")
        self.log_text.config(highlightbackground="#999", highlightcolor="#666")

        # 🔘 Buttons Frame
        button_subframe = tk.Frame(button_frame, bg="#F0F0F0")
        button_subframe.pack(pady=10)

        for i in range(2):
            button_subframe.columnconfigure(i, weight=1)

        def create_stylish_button(text, command, row, column, color, bgcolor):
            btn = tk.Button(
                button_subframe, text=text, command=command, width=14,
                font=("Arial", 10, "bold"), bg=bgcolor, fg="white", bd=3,
                relief="raised", activebackground=color, activeforeground="white",
                cursor="hand2"
            )
            btn.grid(row=row, column=column, padx=8, pady=4, sticky="ew")
            return btn

        create_stylish_button("🚀 Build ANN", self.start_training, 0, 0, "#007BFF", "#005A9E")
        create_stylish_button("💾 Save ANN", self.save_ann_model, 0, 1, "#28A745", "#218838")
        create_stylish_button("📊 Save Pred", self.save_ANN_predicted_values, 1, 0, "#FFC107", "#D39E00")
        create_stylish_button("🔬 ANN Test", self.test_universal_model, 1, 1, "#DC3545", "#C82333")

    def start_training(self):
        try:
            import threading
            """ Starts ANN training in a separate thread to keep GUI responsive """
            training_thread = threading.Thread(target=self.build_ann_model)
            training_thread.start()
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")


    def build_ann_model(self):
        try:
            from sklearn.model_selection import GridSearchCV, train_test_split
            from sklearn.preprocessing import StandardScaler
            import tensorflow as tf
            import numpy as np
            import logging
            import os

            # --- FIX: Silence TensorFlow Retracing Warnings ---
            os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'  # Hide C++ warnings
            tf.get_logger().setLevel('ERROR')         # Hide Python warnings
            tf.autograph.set_verbosity(0)             # Hide Autograph warnings
            # --------------------------------------------------
            
            # SciKeras is required to bridge TensorFlow/Keras with scikit-learn's GridSearchCV
            
            # SciKeras is required to bridge TensorFlow/Keras with scikit-learn's GridSearchCV
            try:
                from scikeras.wrappers import KerasRegressor
            except ImportError:
                self.log_text.insert(tk.END, "❌ SciKeras is required for GridSearch. Please install it by running:\npip install scikeras\n")
                self.log_text.update_idletasks()
                return

            if self.data is not None:
                self.log_text.delete(1.0, tk.END)
                self.log_text.insert(tk.END, "🚀 Initializing ANN Grid Search...\n")
                self.log_text.update_idletasks()

                X = self.input_data
                y = self.reference_values

                X_train, X_test, self.y_train, self.y_test = self._split_for("ANN", X, y)

                self.scaler_ann = StandardScaler()
                X_train_scale = self.scaler_ann.fit_transform(X_train)
                X_test_scale = self.scaler_ann.transform(X_test)

                # Parse inputs from UI into lists for Grid Search
                epochs_list = [int(x.strip()) for x in self.epochs_var.get().split(',')]
                lr_list = [float(x.strip()) for x in self.learning_rate_var.get().split(',')]
                dropout_list = [float(x.strip()) for x in self.dropout_var.get().split(',')]
                layers_list = [int(x.strip()) for x in self.hidden_layers_var.get().split(',')]
                sizes_list = [int(x.strip()) for x in self.layer_sizes_var.get().split(',')]
                
                # Gather selected activation functions
                selected_activations = []
                if self.act_relu_var.get(): selected_activations.append('relu')
                if self.act_tanh_var.get(): selected_activations.append('tanh')
                if self.act_sigmoid_var.get(): selected_activations.append('sigmoid')
                if self.act_linear_var.get(): selected_activations.append('linear')

                if not selected_activations:
                    self.log_text.insert(tk.END, "❌ Error: Please select at least one Activation Function.\n")
                    self.log_text.see(tk.END)
                    return

                enable_batch_norm = self.batch_norm_var.get()

                # --- FIX: Find out how many reference targets we are predicting ---
                output_nodes = self.y_train.shape[1] if self.y_train.ndim > 1 else 1

                # Define the dynamic model builder function (Funnel Architecture)
                def build_fn(hidden_layers=1, layer_size=64, activation='relu', learning_rate=0.001, dropout_rate=0.2):
                    model = tf.keras.Sequential()
                    model.add(tf.keras.Input(shape=(X_train_scale.shape[1],)))
                    
                    current_neurons = layer_size  # Start with the size provided by GridSearch
                    
                    for i in range(hidden_layers):
                        model.add(tf.keras.layers.Dense(current_neurons, activation=activation))
                        
                        if enable_batch_norm:
                            model.add(tf.keras.layers.BatchNormalization())
                            
                        model.add(tf.keras.layers.Dropout(dropout_rate))
                        
                        # Halve the neurons for the next layer (e.g., 128 -> 64 -> 32)
                        current_neurons = max(current_neurons // 2, 8) 
                        
                    # --- FIX: Dynamic output layer handles single OR multiple references ---
                    model.add(tf.keras.layers.Dense(output_nodes))
                    
                    optimizer = tf.keras.optimizers.Adam(learning_rate=learning_rate)
                    model.compile(optimizer=optimizer, loss='mean_squared_error', metrics=['mae'])
                    return model

                # Wrap the model for Scikit-Learn
                keras_model = KerasRegressor(
                    model=build_fn, 
                    hidden_layers=1, 
                    layer_size=64, 
                    activation='relu', 
                    learning_rate=0.001, 
                    dropout_rate=0.2, 
                    verbose=0
                )

                # Construct Parameter Grid
                param_grid = {
                    'hidden_layers': layers_list,
                    'layer_size': sizes_list,
                    'activation': selected_activations,
                    'learning_rate': lr_list,
                    'dropout_rate': dropout_list,
                    'epochs': epochs_list,
                    'batch_size': [32]
                }

                self.log_text.insert(tk.END, f"🔍 Parameter Grid Constructed:\n{param_grid}\n")
                self.log_text.insert(tk.END, "\n⏳ Running GridSearchCV... (this may take a while depending on grid size)\n")
                self.log_text.see(tk.END)
                self.log_text.update_idletasks()

                # Execute Grid Search
                grid = GridSearchCV(estimator=keras_model, param_grid=param_grid, cv=self._splits['ANN']['cv'], n_jobs=1, scoring='neg_mean_squared_error')
                grid_result = grid.fit(X_train_scale, self.y_train)

                self.log_text.insert(tk.END, f"\n🌟 Best Score (Neg MSE): {grid_result.best_score_:.4f}\n")
                self.log_text.insert(tk.END, f"🏆 Best Parameters: {grid_result.best_params_}\n")
                
                # Extract the underlying best Keras model
                self.model_ann = grid_result.best_estimator_.model_

                # Predictions
                self.y_train_pred_ANN = self.model_ann.predict(X_train_scale)
                self.y_test_pred_ANN = self.model_ann.predict(X_test_scale)

                # Evaluate final best model on test set
                test_loss, test_mae = self.model_ann.evaluate(X_test_scale, self.y_test, verbose=0)

                self.log_text.insert(tk.END, f"\n✅ Evaluation on Test Data:\nTest Loss: {test_loss:.4f}\nTest MAE: {test_mae:.4f}\n")
                self.log_text.see(tk.END)
                self.log_text.update_idletasks()

                messagebox.showinfo("GridSearch Complete", f"Best Params Found:\n{grid_result.best_params_}\n\nTest MAE: {test_mae:.4f}")

            else:
                messagebox.showwarning("Warning", "No data loaded.")

        except Exception as e:
            import traceback
            traceback.print_exc()
            self.log_text.insert(tk.END, f"\n❌ Error: {e}\n")
            self.log_text.see(tk.END)
            self.log_text.update_idletasks()
            messagebox.showerror("Error", f"{e}")


    def save_ann_model(self):
        if getattr(self, 'model_ann', None) is None or getattr(self, 'scaler_ann', None) is None:
            messagebox.showwarning("Warning", "No ANN model and/or scaler available to save.")
            return
        self._save_model_universal(
            model=self.model_ann,
            scaler=self.scaler_ann,
            model_name="ANN",
            prefix='model',
            extra_fields={
                "pca_model": getattr(self, 'pca_model_ann', None),
            }
        )

    def save_ANN_predicted_values(self):
        
        try:
            # Check if predicted values are available
            if hasattr(self, 'y_train_pred_ANN') and hasattr(self, 'y_test_pred_ANN'):

                # ==========================================
                # 1. SAVE TRAIN DATA
                # ==========================================
                messagebox.showinfo("Success", "Save the train predict data file")
                file_path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path:
                    # --- FIX: Safely convert to 2D (Handles both 1-column and multi-column reference data) ---
                    y_train_2d = self.y_train.reshape(-1, 1) if self.y_train.ndim == 1 else self.y_train
                    y_train_pred_2d = self.y_train_pred_ANN.reshape(-1, 1) if self.y_train_pred_ANN.ndim == 1 else self.y_train_pred_ANN
                    
                    train_dict = {}
                    num_refs = y_train_2d.shape[1]
                    
                    # Dynamically create columns based on how many references exist
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        train_dict[f"Train Reference Value{col_suffix}"] = y_train_2d[:, i]
                        train_dict[f"Train Predicted Value{col_suffix}"] = y_train_pred_2d[:, i]

                    # Combine and Save
                    data_to_save = pd.DataFrame(train_dict)
                    data_to_save.to_excel(file_path, index=False)
                    messagebox.showinfo("Success", "Predicted training values successfully saved.")

                # ==========================================
                # 2. SAVE TEST DATA
                # ==========================================
                messagebox.showinfo("Success", "Save the test predict data file")
                file_path1 = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path1:
                    # --- FIX: Safely convert to 2D ---
                    y_test_2d = self.y_test.reshape(-1, 1) if self.y_test.ndim == 1 else self.y_test
                    y_test_pred_2d = self.y_test_pred_ANN.reshape(-1, 1) if self.y_test_pred_ANN.ndim == 1 else self.y_test_pred_ANN
                    
                    test_dict = {}
                    num_refs = y_test_2d.shape[1]
                    
                    # Dynamically create columns based on how many references exist
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        test_dict[f"Test Reference Value{col_suffix}"] = y_test_2d[:, i]
                        test_dict[f"Test Predicted Value{col_suffix}"] = y_test_pred_2d[:, i]

                    # Combine and Save
                    data_to_save_test = pd.DataFrame(test_dict)
                    data_to_save_test.to_excel(file_path1, index=False)
                    messagebox.showinfo("Success", "Predicted test values successfully saved.")
            else:
                messagebox.showwarning("Warning", "No predicted data available to save.")
                
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred: {e}")

    def plot_training_ANN(self, history):
        try:
                self.ax_model.clear()
                self.ax_model.plot(history.history['loss'], label='Training Loss')
                self.ax_model.plot(history.history['val_loss'], label='Validation Loss')
                self.ax_model.set_xlabel('Epochs')
                self.ax_model.set_ylabel('Loss')
                self.ax_model.set_title('Training and Validation Loss')
                self.ax_model.legend()
                self.canvas_model.draw()

        except Exception as e:
            messagebox.showerror("error",f"{e}")                
        ############################################ END OF ANN SUB TAB ###############################################

######################################################## start of KNN SUB TAB ########################################################

# =========================================================================
    # KNN TAB & UI
    # =========================================================================
    def create_knn_tab(self):
        
        # 🎨 Main Frame with Padding and Background Color
        button_frame = tk.Frame(self.knn_tab, bg="#F0F0F0", padx=20, pady=20)
        button_frame.pack(fill=tk.BOTH, expand=True)

        # 🏗️ Configure columns for responsiveness
        for i in range(6):
            button_frame.columnconfigure(i, weight=1)

        # 🎯 Hyperparameter Frame (Fancy Look)
        hyper_frame = tk.LabelFrame(
            button_frame, text="🔧 KNN Hyperparameters (Use commas for Grid Search)", bg="#FFFFFF", fg="#333",
            padx=15, pady=10, font=("Arial", 12, "bold"), bd=3, relief="ridge"
        )
        hyper_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        # 📊 Variables (Accepting comma-separated values for GridSearchCV)
        self.knn_n_neighbors_var = tk.StringVar(value="3, 5, 7")
        self.knn_weights_var = tk.StringVar(value="uniform, distance")
        self.knn_algorithm_var = tk.StringVar(value="auto")
        self.knn_p_var = tk.StringVar(value="1, 2") # 1 = Manhattan, 2 = Euclidean

        # 🔀 Configure columns for hyper_frame
        for i in range(6):
            hyper_frame.columnconfigure(i, weight=1)

        # 🎭 Labels & Inputs
        def create_label(text, row, column, color):
            tk.Label(hyper_frame, text=text, bg="#FFFFFF", fg=color, font=("Arial", 10, "bold")).grid(row=row, column=column, padx=8, pady=4, sticky="w")

        def create_entry(variable, row, column):
            tk.Entry(hyper_frame, textvariable=variable, width=15, font=("Arial", 10), bd=2, relief="solid").grid(row=row, column=column, padx=8, pady=4, sticky="w")

        # Row 0: Basic Params
        create_label("👥 N-Neighbors (K):", 0, 0, "#007BFF")
        create_entry(self.knn_n_neighbors_var, 0, 1)

        create_label("⚖️ Weights:", 0, 2, "#28A745")
        create_entry(self.knn_weights_var, 0, 3)

        # Row 1: Distance & Alg Params
        create_label("📏 Distance Metric (p):", 1, 0, "#FFC107")
        create_entry(self.knn_p_var, 1, 1)
        tk.Label(hyper_frame, text="(1=Manhattan, 2=Euclidean)", bg="#FFFFFF", fg="#666", font=("Arial", 8, "italic")).grid(row=1, column=2, sticky="w")

        create_label("⚙️ Algorithm:", 1, 3, "#6F42C1")
        create_entry(self.knn_algorithm_var, 1, 4)

        # Row 2: Log Display
        self.knn_log_text = tk.Text(
            hyper_frame, height=10, width=70, bg="#FAFAFA", fg="#222",
            font=("Courier", 10), bd=2, relief="solid", wrap="word"
        )
        self.knn_log_text.grid(row=2, column=0, columnspan=6, pady=12, sticky="ew")
        self.knn_log_text.config(highlightbackground="#999", highlightcolor="#666")

        # 🔘 Buttons Frame
        button_subframe = tk.Frame(button_frame, bg="#F0F0F0")
        button_subframe.pack(pady=10)

        for i in range(2):
            button_subframe.columnconfigure(i, weight=1)

        def create_stylish_button(text, command, row, column, color, bgcolor):
            btn = tk.Button(
                button_subframe, text=text, command=command, width=14,
                font=("Arial", 10, "bold"), bg=bgcolor, fg="white", bd=3,
                relief="raised", activebackground=color, activeforeground="white",
                cursor="hand2"
            )
            btn.grid(row=row, column=column, padx=8, pady=4, sticky="ew")
            return btn

        create_stylish_button("🚀 Build KNN", self.start_knn_training, 0, 0, "#007BFF", "#005A9E")
        create_stylish_button("💾 Save KNN", self.save_knn_model, 0, 1, "#28A745", "#218838")
        create_stylish_button("📊 Save Pred", self.save_KNN_predicted_values, 1, 0, "#FFC107", "#D39E00")
        create_stylish_button("🔬 KNN Test", getattr(self, "test_universal_model", lambda: None), 1, 1, "#DC3545", "#C82333")

    # =========================================================================
    # KNN LOGIC & TRAINING
    # =========================================================================
    def start_knn_training(self):
        try:
            """ Starts KNN training in a separate thread to keep GUI responsive """
            training_thread = threading.Thread(target=self.build_knn_model)
            training_thread.start()
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

    def build_knn_model(self):
        try:

            if self.data is None:
                messagebox.showwarning("Warning", "No data loaded.")
                return

            self.knn_log_text.delete(1.0, tk.END)
            self.knn_log_text.insert(tk.END, "🚀 Initializing KNN Grid Search...\n")
            self.knn_log_text.update_idletasks()

            # Separate features and target
            X = self.input_data
            y = self.reference_values

            # Split the data
            X_train, X_test, self.y_train_knn, self.y_test_knn = self._split_for("KNN", X, y)

            # Normalize the features
            self.scaler_knn = StandardScaler()
            X_train_scale = self.scaler_knn.fit_transform(X_train)
            X_test_scale = self.scaler_knn.transform(X_test)

            # --- Parse inputs from UI into lists for Grid Search ---
            try:
                n_neighbors_list = [int(x.strip()) for x in self.knn_n_neighbors_var.get().split(',')]
                weights_list = [x.strip() for x in self.knn_weights_var.get().split(',')]
                algorithm_list = [x.strip() for x in self.knn_algorithm_var.get().split(',')]
                p_list = [int(x.strip()) for x in self.knn_p_var.get().split(',')]
            except ValueError:
                self.knn_log_text.insert(tk.END, "❌ Error: Invalid hyperparameter inputs. Please check your commas and numbers.\n")
                return

            # Construct Parameter Grid
            param_grid = {
                'n_neighbors': n_neighbors_list,
                'weights': weights_list,
                'algorithm': algorithm_list,
                'p': p_list
            }

            self.knn_log_text.insert(tk.END, f"🔍 Parameter Grid Constructed:\n{param_grid}\n")
            self.knn_log_text.insert(tk.END, "\n⏳ Running GridSearchCV...\n")
            self.knn_log_text.see(tk.END)
            self.knn_log_text.update_idletasks()

            # Note: KNeighborsRegressor natively supports Multi-Output! No wrapper needed.
            base_knn = KNeighborsRegressor()

            # Execute Grid Search
            grid = GridSearchCV(estimator=base_knn, param_grid=param_grid, cv=self._splits['KNN']['cv'], n_jobs=1, scoring='neg_mean_squared_error')
            grid_result = grid.fit(X_train_scale, self.y_train_knn)

            self.knn_log_text.insert(tk.END, f"\n🌟 Best Score (Neg MSE): {grid_result.best_score_:.4f}\n")
            self.knn_log_text.insert(tk.END, f"🏆 Best Parameters: {grid_result.best_params_}\n")
            
            # Extract the best model
            self.model_knn = grid_result.best_estimator_

            # Predictions
            self.y_train_pred_knn = self.model_knn.predict(X_train_scale)
            self.y_test_pred_knn = self.model_knn.predict(X_test_scale)

            # Evaluate final best model
            r2_train = r2_score(self.y_train_knn, self.y_train_pred_knn)
            r2_test = r2_score(self.y_test_knn, self.y_test_pred_knn)
            rmse_train = np.sqrt(mean_squared_error(self.y_train_knn, self.y_train_pred_knn))
            rmse_test = np.sqrt(mean_squared_error(self.y_test_knn, self.y_test_pred_knn))

            self.knn_log_text.insert(tk.END, f"\n✅ Evaluation on Train Data:\nTrain R²: {r2_train:.4f} | Train RMSE: {rmse_train:.4f}\n")
            self.knn_log_text.insert(tk.END, f"✅ Evaluation on Test Data:\nTest R²: {r2_test:.4f} | Test RMSE: {rmse_test:.4f}\n")
            self.knn_log_text.see(tk.END)

            # --- PLOT RESULTS ---
            if hasattr(self, 'ax_model'):
                self.ax_model.clear()
                
                # Plot safely for 1D or 2D references
                if self.y_train_knn.ndim > 1 and self.y_train_knn.shape[1] > 1:
                    for i in range(self.y_train_knn.shape[1]):
                        self.ax_model.scatter(self.y_train_knn[:, i], self.y_train_pred_knn[:, i], label=f"Train Target {i+1}", alpha=0.6)
                        self.ax_model.scatter(self.y_test_knn[:, i], self.y_test_pred_knn[:, i], label=f"Test Target {i+1}", alpha=0.6, marker='x')
                else:
                    self.ax_model.scatter(self.y_train_knn, self.y_train_pred_knn, color="blue", label="Train Data", alpha=0.6)
                    self.ax_model.scatter(self.y_test_knn, self.y_test_pred_knn, color="red", label="Test Data", alpha=0.6)

                # Diagonal reference line (Perfect Predictions)
                min_val = min(y.min(), self.y_train_pred_knn.min(), self.y_test_pred_knn.min())
                max_val = max(y.max(), self.y_train_pred_knn.max(), self.y_test_pred_knn.max())
                self.ax_model.plot([min_val, max_val], [min_val, max_val], "--", color="black", lw=2)

                self.ax_model.set_xlabel("Actual Values", fontsize=12)
                self.ax_model.set_ylabel("Predicted Values", fontsize=12)
                self.ax_model.set_title("KNN Prediction Performance", fontsize=14)
                self.ax_model.legend()
                self.ax_model.grid(True, linestyle="--", alpha=0.7)
                self.canvas_model.draw()

            messagebox.showinfo("GridSearch Complete", f"Best Params Found:\n{grid_result.best_params_}\n\nTest R²: {r2_test:.4f}")

        except Exception as e:
            traceback.print_exc()
            self.knn_log_text.insert(tk.END, f"\n❌ Error: {e}\n")
            self.knn_log_text.see(tk.END)
            messagebox.showerror("Error", f"{e}")

    # =========================================================================
    # KNN SAVING METHODS
    # =========================================================================
    def save_knn_model(self):
        if getattr(self, 'model_knn', None) is None or getattr(self, 'scaler_knn', None) is None:
            messagebox.showwarning("Warning", "No KNN model and/or scaler available to save.")
            return
        self._save_model_universal(
            model=self.model_knn,
            scaler=self.scaler_knn,
            model_name="KNN",
            prefix='model',
            extra_fields={
                "pca_model": getattr(self, 'pca_model_knn', None),
            }
        )

    def save_KNN_predicted_values(self):
        
        try:
            if hasattr(self, 'y_train_pred_knn') and hasattr(self, 'y_test_pred_knn'):

                # 1. SAVE TRAIN DATA
                messagebox.showinfo("Success", "Save the train predict data file")
                file_path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path:
                    y_train_2d = self.y_train_knn.reshape(-1, 1) if self.y_train_knn.ndim == 1 else self.y_train_knn
                    y_train_pred_2d = self.y_train_pred_knn.reshape(-1, 1) if self.y_train_pred_knn.ndim == 1 else self.y_train_pred_knn
                    
                    train_dict = {}
                    num_refs = y_train_2d.shape[1]
                    
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        train_dict[f"Train Reference Value{col_suffix}"] = y_train_2d[:, i]
                        train_dict[f"Train Predicted Value{col_suffix}"] = y_train_pred_2d[:, i]

                    data_to_save = pd.DataFrame(train_dict)
                    data_to_save.to_excel(file_path, index=False)
                    messagebox.showinfo("Success", "Predicted training values successfully saved.")

                # 2. SAVE TEST DATA
                messagebox.showinfo("Success", "Save the test predict data file")
                file_path1 = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path1:
                    y_test_2d = self.y_test_knn.reshape(-1, 1) if self.y_test_knn.ndim == 1 else self.y_test_knn
                    y_test_pred_2d = self.y_test_pred_knn.reshape(-1, 1) if self.y_test_pred_knn.ndim == 1 else self.y_test_pred_knn
                    
                    test_dict = {}
                    num_refs = y_test_2d.shape[1]
                    
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        test_dict[f"Test Reference Value{col_suffix}"] = y_test_2d[:, i]
                        test_dict[f"Test Predicted Value{col_suffix}"] = y_test_pred_2d[:, i]

                    data_to_save_test = pd.DataFrame(test_dict)
                    data_to_save_test.to_excel(file_path1, index=False)
                    messagebox.showinfo("Success", "Predicted test values successfully saved.")
            else:
                messagebox.showwarning("Warning", "No predicted data available to save.")
                
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred: {e}")

#######################################################  end of KNN SUB TAB #######################################################
    
############################################# start of SVM SUB TAB ###############################################

    # =========================================================================
    # SVM TAB & UI
    # =========================================================================
    def create_svm_tab(self):
        
        # 🎨 Main Frame with Padding and Background Color
        button_frame = tk.Frame(self.svm_tab, bg="#F0F0F0", padx=20, pady=20)
        button_frame.pack(fill=tk.BOTH, expand=True)

        # 🏗️ Configure columns for responsiveness
        for i in range(6):
            button_frame.columnconfigure(i, weight=1)

        # 🎯 Hyperparameter Frame (Fancy Look)
        hyper_frame = tk.LabelFrame(
            button_frame, text="🔧 SVM Hyperparameters (Use commas for Grid Search)", bg="#FFFFFF", fg="#333",
            padx=15, pady=10, font=("Arial", 12, "bold"), bd=3, relief="ridge"
        )
        hyper_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        # 📊 Variables (Accepting comma-separated values for GridSearchCV)
        self.kernel_var = tk.StringVar(value="linear, rbf")
        self.c_var = tk.StringVar(value="0.1, 1.0, 10.0")
        self.gamma_var = tk.StringVar(value="scale, 0.1, 1.0")

        # 🔀 Configure columns for hyper_frame
        for i in range(6):
            hyper_frame.columnconfigure(i, weight=1)

        # 🎭 Labels & Inputs
        def create_label(text, row, column, color):
            tk.Label(hyper_frame, text=text, bg="#FFFFFF", fg=color, font=("Arial", 10, "bold")).grid(row=row, column=column, padx=8, pady=4, sticky="w")

        def create_entry(variable, row, column):
            tk.Entry(hyper_frame, textvariable=variable, width=18, font=("Arial", 10), bd=2, relief="solid").grid(row=row, column=column, padx=8, pady=4, sticky="w")

        # Row 0: Basic Params
        create_label("🔧 Kernel(s):", 0, 0, "#007BFF")
        # Note: Switched Combobox to Entry so users can easily type multiple kernels
        create_entry(self.kernel_var, 0, 1)

        create_label("⚖️ C (Penalty):", 0, 2, "#28A745")
        create_entry(self.c_var, 0, 3)

        create_label("📈 Gamma:", 0, 4, "#DC3545")
        create_entry(self.gamma_var, 0, 5)

        # Row 1: Log Display
        self.svm_log_text = tk.Text(
            hyper_frame, height=10, width=70, bg="#FAFAFA", fg="#222",
            font=("Courier", 10), bd=2, relief="solid", wrap="word"
        )
        self.svm_log_text.grid(row=1, column=0, columnspan=6, pady=12, sticky="ew")
        self.svm_log_text.config(highlightbackground="#999", highlightcolor="#666")

        # 🔘 Buttons Frame
        button_subframe = tk.Frame(button_frame, bg="#F0F0F0")
        button_subframe.pack(pady=10)

        for i in range(2):
            button_subframe.columnconfigure(i, weight=1)

        def create_stylish_button(text, command, row, column, color, bgcolor):
            btn = tk.Button(
                button_subframe, text=text, command=command, width=14,
                font=("Arial", 10, "bold"), bg=bgcolor, fg="white", bd=3,
                relief="raised", activebackground=color, activeforeground="white",
                cursor="hand2"
            )
            btn.grid(row=row, column=column, padx=8, pady=4, sticky="ew")
            return btn

        create_stylish_button("🚀 Build SVM", self.start_svm_training, 0, 0, "#007BFF", "#005A9E")
        create_stylish_button("💾 Save SVM", self.save_svm_model, 0, 1, "#28A745", "#218838")
        create_stylish_button("📊 Save Pred", self.save_SVM_predicted_values, 1, 0, "#FFC107", "#D39E00")
        create_stylish_button("🔬 SVM Test", getattr(self, "test_universal_model", lambda: None), 1, 1, "#DC3545", "#C82333")

    # =========================================================================
    # SVM LOGIC & TRAINING
    # =========================================================================
    def start_svm_training(self):
        import threading
        from tkinter import messagebox
        try:
            """ Starts SVM training in a separate thread to keep GUI responsive """
            training_thread = threading.Thread(target=self.build_svm_model)
            training_thread.start()
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")


    def build_svm_model(self):
        try:
            from sklearn.svm import SVR
            from sklearn.multioutput import MultiOutputRegressor
            from sklearn.model_selection import GridSearchCV, train_test_split
            from sklearn.preprocessing import StandardScaler
            from sklearn.metrics import r2_score, mean_squared_error
            import numpy as np
            import tkinter as tk
            from tkinter import messagebox

            if self.data is None:
                messagebox.showwarning("Warning", "No data loaded.")
                return

            self.svm_log_text.delete(1.0, tk.END)
            self.svm_log_text.insert(tk.END, "🚀 Initializing SVM Grid Search...\n")
            self.svm_log_text.update_idletasks()

            # Separate features and target
            X = self.input_data
            y = self.reference_values

            # Split the data
            X_train, X_test, self.y_train, self.y_test = self._split_for("SVM", X, y)

            # Normalize the features
            self.scaler_svm = StandardScaler()
            X_train_scale = self.scaler_svm.fit_transform(X_train)
            X_test_scale = self.scaler_svm.transform(X_test)

            # --- Parse inputs from UI into lists for Grid Search ---
            try:
                kernel_raw = str(self.kernel_var.get()).strip()
                kernel_list = [k.strip() for k in kernel_raw.split(',')] if kernel_raw else ['rbf']
                
                c_raw = str(self.c_var.get()).strip()
                c_list = [float(x.strip()) for x in c_raw.split(',')] if c_raw else [1.0]
                if any(c <= 0 for c in c_list): raise ValueError("All C values must be positive.")
                
                gamma_raw = str(self.gamma_var.get()).strip()
                gamma_list = []
                if gamma_raw:
                    for g in gamma_raw.split(','):
                        g = g.strip()
                        try:
                            gamma_val = float(g)
                            if gamma_val <= 0: raise ValueError("Numeric Gamma values must be positive.")
                            gamma_list.append(gamma_val)
                        except ValueError as ve:
                            if "could not convert" in str(ve).lower():
                                gamma_list.append(g) # Handles strings like 'scale' or 'auto'
                            else:
                                raise ve
                else:
                    gamma_list = ['scale']

            except ValueError as e:
                self.svm_log_text.insert(tk.END, f"❌ Error: Invalid hyperparameter inputs.\nDetails: {e}\n")
                return

            # Construct Parameter Grid & Wrapper
            base_svm = SVR()
            if self.y_train.ndim > 1 and self.y_train.shape[1] > 1:
                model_to_search = MultiOutputRegressor(base_svm)
                param_grid = {
                    'estimator__kernel': kernel_list,
                    'estimator__C': c_list,
                    'estimator__gamma': gamma_list
                }
            else:
                model_to_search = base_svm
                param_grid = {
                    'kernel': kernel_list,
                    'C': c_list,
                    'gamma': gamma_list
                }

            self.svm_log_text.insert(tk.END, f"🔍 Parameter Grid Constructed:\n{param_grid}\n")
            self.svm_log_text.insert(tk.END, "\n⏳ Running GridSearchCV...\n")
            self.svm_log_text.see(tk.END)
            self.svm_log_text.update_idletasks()

            # Execute Grid Search
            grid_search = GridSearchCV(
                estimator=model_to_search,
                param_grid=param_grid,
                cv=self._splits['SVM']['cv'],
                scoring='neg_mean_squared_error',
                n_jobs=1
            )
            grid_search.fit(X_train_scale, self.y_train)

            self.svm_log_text.insert(tk.END, f"\n🌟 Best Score (Neg MSE): {grid_search.best_score_:.4f}\n")
            best_params = grid_search.best_params_
            clean_params = {k.replace('estimator__', ''): v for k, v in best_params.items()}
            self.svm_log_text.insert(tk.END, f"🏆 Best Parameters: {clean_params}\n")

            # Extract best model
            self.svm_model = grid_search.best_estimator_

            # Predictions
            self.y_pred_train_svm = self.svm_model.predict(X_train_scale)
            self.y_pred_test_svm = self.svm_model.predict(X_test_scale)

            # Evaluate final best model
            r2_train = r2_score(self.y_train, self.y_pred_train_svm)
            r2_test = r2_score(self.y_test, self.y_pred_test_svm)
            rmse_train = np.sqrt(mean_squared_error(self.y_train, self.y_pred_train_svm))
            rmse_test = np.sqrt(mean_squared_error(self.y_test, self.y_pred_test_svm))

            self.svm_log_text.insert(tk.END, f"\n✅ Evaluation on Train Data:\nTrain R²: {r2_train:.4f} | Train RMSE: {rmse_train:.4f}\n")
            self.svm_log_text.insert(tk.END, f"✅ Evaluation on Test Data:\nTest R²: {r2_test:.4f} | Test RMSE: {rmse_test:.4f}\n")
            self.svm_log_text.see(tk.END)

            # --- PLOT RESULTS ---
            if hasattr(self, 'ax_model'):
                self.ax_model.clear()
                
                # Plot safely for 1D or 2D references
                if self.y_train.ndim > 1 and self.y_train.shape[1] > 1:
                    for i in range(self.y_train.shape[1]):
                        self.ax_model.scatter(self.y_train[:, i], self.y_pred_train_svm[:, i], label=f"Train Target {i+1}", alpha=0.6)
                        self.ax_model.scatter(self.y_test[:, i], self.y_pred_test_svm[:, i], label=f"Test Target {i+1}", alpha=0.6, marker='x')
                else:
                    self.ax_model.scatter(self.y_train, self.y_pred_train_svm, color="blue", label="Train Data", alpha=0.6)
                    self.ax_model.scatter(self.y_test, self.y_pred_test_svm, color="red", label="Test Data", alpha=0.6)

                # Diagonal reference line (Perfect Predictions)
                min_val = min(y.min(), self.y_pred_train_svm.min(), self.y_pred_test_svm.min())
                max_val = max(y.max(), self.y_pred_train_svm.max(), self.y_pred_test_svm.max())
                self.ax_model.plot([min_val, max_val], [min_val, max_val], "--", color="black", lw=2)

                self.ax_model.set_xlabel("Actual Values", fontsize=12)
                self.ax_model.set_ylabel("Predicted Values", fontsize=12)
                self.ax_model.set_title("SVM Prediction Performance", fontsize=14)
                self.ax_model.legend()
                self.ax_model.grid(True, linestyle="--", alpha=0.7)
                self.canvas_model.draw()

            messagebox.showinfo("GridSearch Complete", f"Best Params Found:\n{clean_params}\n\nTest R²: {r2_test:.4f}")

        except Exception as e:
            import traceback
            traceback.print_exc()
            self.svm_log_text.insert(tk.END, f"\n❌ Error: {e}\n")
            self.svm_log_text.see(tk.END)
            messagebox.showerror("Error", f"{e}")
    # =========================================================================
    # SVM SAVING METHODS
    # =========================================================================
    def save_svm_model(self):
        if getattr(self, 'svm_model', None) is None or getattr(self, 'scaler_svm', None) is None:
            messagebox.showwarning("Warning", "No SVM model and/or scaler available to save.")
            return
        self._save_model_universal(
            model=self.svm_model,
            scaler=self.scaler_svm,
            model_name="SVM",
            prefix='model',
            extra_fields={
                "pca_model": getattr(self, 'pca_model_svm', None),
            }
        )

    def save_SVM_predicted_values(self):
        
        try:
            if hasattr(self, 'y_pred_train_svm') and hasattr(self, 'y_pred_test_svm'):

                # 1. SAVE TRAIN DATA
                messagebox.showinfo("Success", "Save the train predict data file")
                file_path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path:
                    y_train_2d = self.y_train.reshape(-1, 1) if self.y_train.ndim == 1 else self.y_train
                    y_train_pred_2d = self.y_pred_train_svm.reshape(-1, 1) if self.y_pred_train_svm.ndim == 1 else self.y_pred_train_svm
                    
                    train_dict = {}
                    num_refs = y_train_2d.shape[1]
                    
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        train_dict[f"Train Reference Value{col_suffix}"] = y_train_2d[:, i]
                        train_dict[f"Train Predicted Value{col_suffix}"] = y_train_pred_2d[:, i]

                    data_to_save = pd.DataFrame(train_dict)
                    data_to_save.to_excel(file_path, index=False)
                    messagebox.showinfo("Success", "Predicted training values successfully saved.")

                # 2. SAVE TEST DATA
                messagebox.showinfo("Success", "Save the test predict data file")
                file_path1 = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path1:
                    y_test_2d = self.y_test.reshape(-1, 1) if self.y_test.ndim == 1 else self.y_test
                    y_test_pred_2d = self.y_pred_test_svm.reshape(-1, 1) if self.y_pred_test_svm.ndim == 1 else self.y_pred_test_svm
                    
                    test_dict = {}
                    num_refs = y_test_2d.shape[1]
                    
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        test_dict[f"Test Reference Value{col_suffix}"] = y_test_2d[:, i]
                        test_dict[f"Test Predicted Value{col_suffix}"] = y_test_pred_2d[:, i]

                    data_to_save_test = pd.DataFrame(test_dict)
                    data_to_save_test.to_excel(file_path1, index=False)
                    messagebox.showinfo("Success", "Predicted test values successfully saved.")
            else:
                messagebox.showwarning("Warning", "No predicted data available to save.")
                
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred: {e}")

    ############################################# end of SVM SUB TAB ###############################################

############################################ start of XGBoost ###########################################################
    def create_xgboost_tab(self):
        # 🎨 Main Frame with Padding and Background Color
        button_frame = tk.Frame(self.xgb_tab, bg="#F0F0F0", padx=20, pady=20)
        button_frame.pack(fill=tk.BOTH, expand=True)

        for i in range(6):
            button_frame.columnconfigure(i, weight=1)

        hyper_frame = tk.LabelFrame(
            button_frame, text="🌲 XGBoost Hyperparameters (Use commas for Grid Search)", bg="#FFFFFF", fg="#333",
            padx=15, pady=10, font=("Arial", 12, "bold"), bd=3, relief="ridge"
        )
        hyper_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        # 📊 Variables
        self.n_estimators_var_XGBoost = tk.StringVar(value="50, 100")
        self.max_depth_var_XGBoost = tk.StringVar(value="3, 5")
        self.learning_rate_var_XGBoost = tk.StringVar(value="0.01, 0.1")
        self.subsample_var_XGBoost = tk.StringVar(value="0.8, 1.0")
        self.use_scaler_xgb = tk.BooleanVar(value=False)

        for i in range(6):
            hyper_frame.columnconfigure(i, weight=1)

        def create_label(text, row, column, color):
            return tk.Label(hyper_frame, text=text, bg="#FFFFFF", fg=color, font=("Arial", 10, "bold")).grid(row=row, column=column, padx=8, sticky="w")

        def create_entry(variable, row, column):
            return tk.Entry(hyper_frame, textvariable=variable, width=15, font=("Arial", 10), bd=2, relief="solid").grid(row=row, column=column, padx=8)

        create_label("🌳 Estimators:", 0, 0, "#007BFF")
        create_entry(self.n_estimators_var_XGBoost, 0, 1)

        create_label("📏 Max Depth:", 0, 2, "#28A745")
        create_entry(self.max_depth_var_XGBoost, 0, 3)

        create_label("⚡ Learning Rate:", 0, 4, "#FFC107")
        create_entry(self.learning_rate_var_XGBoost, 0, 5)

        create_label("🔀 Subsample:", 1, 0, "#DC3545")
        create_entry(self.subsample_var_XGBoost, 1, 1)

        self.scaler_checkbox_xgb = tk.Checkbutton(hyper_frame, text="Use StandardScaler", variable=self.use_scaler_xgb, bg="#FFFFFF", font=("Arial", 10, "bold"))
        self.scaler_checkbox_xgb.grid(row=1, column=2, columnspan=2, pady=5)

        self.log_text_xgboost = tk.Text(hyper_frame, height=10, width=70, bg="#FAFAFA", fg="#222", font=("Courier", 10), bd=2, relief="solid", wrap="word")
        self.log_text_xgboost.grid(row=2, column=0, columnspan=6, pady=12, sticky="ew")

        button_subframe = tk.Frame(button_frame, bg="#F0F0F0")
        button_subframe.pack(pady=10)

        for i in range(2):
            button_subframe.columnconfigure(i, weight=1)

        def create_stylish_button(text, command, row, column, color, bgcolor):
            btn = tk.Button(button_subframe, text=text, command=command, width=14, font=("Arial", 10, "bold"), bg=bgcolor, fg="white", bd=3, relief="raised", activebackground=color, activeforeground="white", cursor="hand2")
            btn.grid(row=row, column=column, padx=8, pady=4, sticky="ew")
            return btn

        create_stylish_button("🌲 Train XGBoost", self.start_xgboost_training, 0, 0, "#007BFF", "#005A9E")
        create_stylish_button("💾 Save XGBoost", self.save_xgboost_model, 0, 1, "#28A745", "#218838")
        create_stylish_button("📊 Save Pred", self.save_XGBoost_predicted_values, 1, 0, "#FFC107", "#D39E00")
        create_stylish_button("🔬 XGBoost Test", getattr(self, "test_universal_model", lambda: None), 1, 1, "#DC3545", "#C82333")

    def start_xgboost_training(self):
        import threading
        from tkinter import messagebox
        try:
            threading.Thread(target=self.build_xgboost_model).start()
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

    def build_xgboost_model(self):
        from xgboost import XGBRegressor
        from sklearn.multioutput import MultiOutputRegressor
        from sklearn.model_selection import train_test_split, GridSearchCV
        from sklearn.preprocessing import StandardScaler
        from sklearn.metrics import mean_squared_error, r2_score
        import numpy as np
        import tkinter as tk
        from tkinter import messagebox
        
        try:
            if self.data is None: return messagebox.showwarning("Warning", "No data loaded.")
            self.log_text_xgboost.delete(1.0, tk.END)
            self.log_text_xgboost.insert(tk.END, "🚀 Initializing XGBoost Grid Search...\n")
            
            # Parse inputs
            n_estimators = [int(x.strip()) for x in self.n_estimators_var_XGBoost.get().split(',')]
            max_depth = [int(x.strip()) for x in self.max_depth_var_XGBoost.get().split(',')]
            learning_rate = [float(x.strip()) for x in self.learning_rate_var_XGBoost.get().split(',')]
            subsample = [float(x.strip()) for x in self.subsample_var_XGBoost.get().split(',')]

            X_train, X_test, self.y_train_xgb, self.y_test_xgb = self._split_for("XGBoost", self.input_data, self.reference_values)

            if self.use_scaler_xgb.get():
                self.scaler_xgb = StandardScaler()
                X_train = self.scaler_xgb.fit_transform(X_train)
                X_test = self.scaler_xgb.transform(X_test)
            else:
                self.scaler_xgb = None

            base_xgb = XGBRegressor(random_state=42)
            
            if self.y_train_xgb.ndim > 1 and self.y_train_xgb.shape[1] > 1:
                model_to_search = MultiOutputRegressor(base_xgb)
                param_grid = {'estimator__n_estimators': n_estimators, 'estimator__max_depth': max_depth, 'estimator__learning_rate': learning_rate, 'estimator__subsample': subsample}
            else:
                model_to_search = base_xgb
                param_grid = {'n_estimators': n_estimators, 'max_depth': max_depth, 'learning_rate': learning_rate, 'subsample': subsample}

            self.log_text_xgboost.insert(tk.END, f"⏳ Running GridSearchCV...\n")
            grid = GridSearchCV(estimator=model_to_search, param_grid=param_grid, cv=self._splits['XGBoost']['cv'], n_jobs=1, scoring='neg_mean_squared_error')
            grid.fit(X_train, self.y_train_xgb)

            self.xgb_model = grid.best_estimator_
            clean_params = {k.replace('estimator__', ''): v for k, v in grid.best_params_.items()}
            
            self.y_train_pred_xgb = self.xgb_model.predict(X_train)
            self.y_test_pred_xgb = self.xgb_model.predict(X_test)

            train_r2 = r2_score(self.y_train_xgb, self.y_train_pred_xgb)
            test_r2 = r2_score(self.y_test_xgb, self.y_test_pred_xgb)
            train_rmse = np.sqrt(mean_squared_error(self.y_train_xgb, self.y_train_pred_xgb))
            test_rmse = np.sqrt(mean_squared_error(self.y_test_xgb, self.y_test_pred_xgb))

            self.log_text_xgboost.insert(tk.END, f"\n🏆 Best Params: {clean_params}\n")
            self.log_text_xgboost.insert(tk.END, f"📈 Train R²: {train_r2:.4f} | Train RMSE: {train_rmse:.4f}\n")
            self.log_text_xgboost.insert(tk.END, f"📉 Test R²: {test_r2:.4f} | Test RMSE: {test_rmse:.4f}\n")
            self.log_text_xgboost.see(tk.END)

# --- PLOT RESULTS ---
            if hasattr(self, 'ax_model'):
                self.ax_model.clear()
                y = self.reference_values
                if self.y_train_xgb.ndim > 1 and self.y_train_xgb.shape[1] > 1:
                    for i in range(self.y_train_xgb.shape[1]):
                        self.ax_model.scatter(self.y_train_xgb[:, i], self.y_train_pred_xgb[:, i], alpha=0.6, label=f"Train Target {i+1}")
                        self.ax_model.scatter(self.y_test_xgb[:, i], self.y_test_pred_xgb[:, i], alpha=0.6, marker='x', label=f"Test Target {i+1}")
                else:
                    self.ax_model.scatter(self.y_train_xgb, self.y_train_pred_xgb, color="blue", label="Train Data", alpha=0.6)
                    self.ax_model.scatter(self.y_test_xgb, self.y_test_pred_xgb, color="red", label="Test Data", alpha=0.6)

                min_val, max_val = y.min(), y.max()
                self.ax_model.plot([min_val, max_val], [min_val, max_val], "--", color="black", lw=2, label="Ideal Fit")
                self.ax_model.set_title("XGBoost Prediction Performance")
                self.ax_model.legend()
                self.canvas_model.draw()
        except Exception as e:
            self.log_text_xgboost.insert(tk.END, f"\n❌ Error: {e}\n")


    def save_xgboost_model(self):
        if getattr(self, 'xgb_model', None) is None:
            messagebox.showwarning("Warning", "No XGBoost model available to save.")
            return
        self._save_model_universal(
            model=self.xgb_model,
            scaler=getattr(self, 'scaler_xgb', None),
            model_name="XGBoost",
            prefix='model',
            extra_fields={
                "pca_model": getattr(self, 'pca_model_xgb', None),
            }
        )

    def save_XGBoost_predicted_values(self):

        try:
            if hasattr(self, 'y_train_pred_xgb') and hasattr(self, 'y_test_pred_xgb'):
                
                # ==========================================
                # 1. SAVE TRAIN DATA
                # ==========================================
                messagebox.showinfo("Success", "Save the train data predicted file")                
                file_path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path:
                    # --- FIX 2: Safely convert to 2D & create dictionary dynamically ---
                    y_train_2d = self.y_train_xgb.reshape(-1, 1) if self.y_train_xgb.ndim == 1 else self.y_train_xgb
                    y_train_pred_2d = self.y_train_pred_xgb.reshape(-1, 1) if self.y_train_pred_xgb.ndim == 1 else self.y_train_pred_xgb
                    
                    train_dict = {}
                    num_refs = y_train_2d.shape[1]
                    
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        train_dict[f"Train Reference Value{col_suffix}"] = y_train_2d[:, i]
                        train_dict[f"Train Predicted Value{col_suffix}"] = y_train_pred_2d[:, i]

                    data_to_save = pd.DataFrame(train_dict)
                    data_to_save.to_excel(file_path, index=False)
                    messagebox.showinfo("Success", "Train data Predicted values successfully saved.")

                # ==========================================
                # 2. SAVE TEST DATA
                # ==========================================
                messagebox.showinfo("Success", "Save the test data predict file")
                file_path1 = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path1:
                    y_test_2d = self.y_test_xgb.reshape(-1, 1) if self.y_test_xgb.ndim == 1 else self.y_test_xgb
                    y_test_pred_2d = self.y_test_pred_xgb.reshape(-1, 1) if self.y_test_pred_xgb.ndim == 1 else self.y_test_pred_xgb
                    
                    test_dict = {}
                    num_refs = y_test_2d.shape[1]
                    
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        test_dict[f"Test Reference Value{col_suffix}"] = y_test_2d[:, i]
                        test_dict[f"Test Predicted Value{col_suffix}"] = y_test_pred_2d[:, i]

                    data_to_save_test = pd.DataFrame(test_dict)
                    data_to_save_test.to_excel(file_path1, index=False)
                    messagebox.showinfo("Success", "Test data Predicted values successfully saved.")
            else:
                messagebox.showwarning("Warning", "No predicted data available to save.")
                
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred: {e}")

    ############################################ end of XGBoost ###########################################################

##################################################start of rf sub tab#####################################
    def create_rf_tab(self):
        button_frame = tk.Frame(self.rf_tab, bg="#F0F0F0", padx=20, pady=20)
        button_frame.pack(fill=tk.BOTH, expand=True)

        hyper_frame = tk.LabelFrame(
            button_frame, text="🌲 Random Forest Hyperparameters (Use commas)", bg="#FFFFFF", fg="#333",
            padx=15, pady=10, font=("Arial", 12, "bold"), bd=3, relief="ridge"
        )
        hyper_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        self.n_estimators_var = tk.StringVar(value="50, 100")
        self.max_depth_var = tk.StringVar(value="None")
        self.min_samples_split_var = tk.StringVar(value="2, 5")
        self.min_samples_leaf_var = tk.StringVar(value="1, 2")
        self.use_scaler_rf = tk.BooleanVar(value=False)

        for i in range(6): hyper_frame.columnconfigure(i, weight=1)

        def create_label(text, row, column, color): tk.Label(hyper_frame, text=text, bg="#FFFFFF", fg=color, font=("Arial", 10, "bold")).grid(row=row, column=column, padx=8, sticky="w")
        def create_entry(variable, row, column): tk.Entry(hyper_frame, textvariable=variable, width=15, font=("Arial", 10), bd=2, relief="solid").grid(row=row, column=column, padx=8)

        create_label("🌳 Estimators:", 0, 0, "#007BFF")
        create_entry(self.n_estimators_var, 0, 1)
        create_label("📏 Max Depth:", 0, 2, "#28A745")
        create_entry(self.max_depth_var, 0, 3)
        create_label("🔀 Min Split:", 0, 4, "#FFC107")
        create_entry(self.min_samples_split_var, 0, 5)
        create_label("🌱 Min Leaf:", 1, 0, "#DC3545")
        create_entry(self.min_samples_leaf_var, 1, 1)

        self.scaler_checkbox_rf = tk.Checkbutton(hyper_frame, text="Use StandardScaler", variable=self.use_scaler_rf, bg="#FFFFFF", font=("Arial", 10, "bold"))
        self.scaler_checkbox_rf.grid(row=1, column=2, columnspan=2, pady=5)

        self.log_text_rf = tk.Text(hyper_frame, height=10, width=70, bg="#FAFAFA", fg="#222", font=("Courier", 10), bd=2, relief="solid", wrap="word")
        self.log_text_rf.grid(row=2, column=0, columnspan=6, pady=12, sticky="ew")

        button_subframe = tk.Frame(button_frame, bg="#F0F0F0")
        button_subframe.pack(pady=10)
        for i in range(2): button_subframe.columnconfigure(i, weight=1)

        def create_stylish_button(text, command, row, column, color, bgcolor):
            btn = tk.Button(button_subframe, text=text, command=command, width=14, font=("Arial", 10, "bold"), bg=bgcolor, fg="white", bd=3, relief="raised", activebackground=color, activeforeground="white", cursor="hand2")
            btn.grid(row=row, column=column, padx=8, pady=4, sticky="ew")
            return btn

        create_stylish_button("🌲 Train RF", self.start_rf_training, 0, 0, "#007BFF", "#005A9E")
        create_stylish_button("💾 Save RF", self.save_rf_model, 0, 1, "#28A745", "#218838")
        create_stylish_button("📊 Save Pred", self.save_RF_predicted_values, 1, 0, "#FFC107", "#D39E00")
        create_stylish_button("🔬 RF Test", getattr(self, "test_universal_model", lambda: None), 1, 1, "#DC3545", "#C82333")

    def start_rf_training(self):
        import threading
        threading.Thread(target=self.build_rf_model).start()

    def build_rf_model(self):
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.model_selection import train_test_split, GridSearchCV
        from sklearn.preprocessing import StandardScaler
        from sklearn.metrics import mean_squared_error, r2_score
        import numpy as np
        import tkinter as tk
        from tkinter import messagebox

        try:
            self.log_text_rf.delete(1.0, tk.END)
            self.log_text_rf.insert(tk.END, "🚀 Initializing Random Forest Grid Search...\n")

            n_estimators = [int(x.strip()) for x in self.n_estimators_var.get().split(',')]
            max_depth = [None if x.strip().lower()=="none" else int(x.strip()) for x in self.max_depth_var.get().split(',')]
            min_split = [int(x.strip()) for x in self.min_samples_split_var.get().split(',')]
            min_leaf = [int(x.strip()) for x in self.min_samples_leaf_var.get().split(',')]

            X_train, X_test, self.y_train_rf, self.y_test_rf = self._split_for("Random Forest", self.input_data, self.reference_values)

            if self.use_scaler_rf.get():
                self.scaler_rf = StandardScaler()
                X_train = self.scaler_rf.fit_transform(X_train)
                X_test = self.scaler_rf.transform(X_test)
            else:
                self.scaler_rf = None

            # Random Forest natively handles Multi-Output!
            param_grid = {'n_estimators': n_estimators, 'max_depth': max_depth, 'min_samples_split': min_split, 'min_samples_leaf': min_leaf}
            base_rf = RandomForestRegressor(random_state=42)

            self.log_text_rf.insert(tk.END, f"⏳ Running GridSearchCV...\n")
            grid = GridSearchCV(estimator=base_rf, param_grid=param_grid, cv=self._splits['Random Forest']['cv'], n_jobs=1, scoring='neg_mean_squared_error')
            grid.fit(X_train, self.y_train_rf)

            self.rf_model = grid.best_estimator_
            
            self.y_train_pred_rf = self.rf_model.predict(X_train)
            self.y_test_pred_rf = self.rf_model.predict(X_test)

            train_r2 = r2_score(self.y_train_rf, self.y_train_pred_rf)
            test_r2 = r2_score(self.y_test_rf, self.y_test_pred_rf)
            train_rmse = np.sqrt(mean_squared_error(self.y_train_rf, self.y_train_pred_rf))
            test_rmse = np.sqrt(mean_squared_error(self.y_test_rf, self.y_test_pred_rf))

            self.log_text_rf.insert(tk.END, f"\n🏆 Best Params: {grid.best_params_}\n")
            self.log_text_rf.insert(tk.END, f"📈 Train R²: {train_r2:.4f} | Train RMSE: {train_rmse:.4f}\n")
            self.log_text_rf.insert(tk.END, f"📉 Test R²: {test_r2:.4f} | Test RMSE: {test_rmse:.4f}\n")

# --- PLOT RESULTS ---
            if hasattr(self, 'ax_model'):
                self.ax_model.clear()
                y = self.reference_values
                if self.y_train_rf.ndim > 1 and self.y_train_rf.shape[1] > 1:
                    for i in range(self.y_train_rf.shape[1]):
                        self.ax_model.scatter(self.y_train_rf[:, i], self.y_train_pred_rf[:, i], alpha=0.6, label=f"Train Target {i+1}")
                        self.ax_model.scatter(self.y_test_rf[:, i], self.y_test_pred_rf[:, i], alpha=0.6, marker='x', label=f"Test Target {i+1}")
                else:
                    self.ax_model.scatter(self.y_train_rf, self.y_train_pred_rf, color="blue", label="Train Data", alpha=0.6)
                    self.ax_model.scatter(self.y_test_rf, self.y_test_pred_rf, color="red", label="Test Data", alpha=0.6)

                min_val, max_val = y.min(), y.max()
                self.ax_model.plot([min_val, max_val], [min_val, max_val], "--", color="black", lw=2, label="Ideal Fit")
                self.ax_model.set_title("Random Forest Prediction Performance")
                self.ax_model.legend()
                self.canvas_model.draw()

        except Exception as e:
            self.log_text_rf.insert(tk.END, f"\n❌ Error: {e}\n")


    def save_rf_model(self):
        if getattr(self, 'rf_model', None) is None:
            messagebox.showwarning("Warning", "No Random Forest model available to save.")
            return
        self._save_model_universal(
            model=self.rf_model,
            scaler=getattr(self, 'scaler_rf', None),
            model_name="Random Forest",
            prefix='model',
            extra_fields={
                "pca_model": getattr(self, 'pca_model_rf', None),
            }
        )

    def save_RF_predicted_values(self):

        try:
            if hasattr(self, 'y_train_pred_rf') and hasattr(self, 'y_test_pred_rf'):
                
                # ==========================================
                # 1. SAVE TRAIN DATA
                # ==========================================
                messagebox.showinfo("Success", "Save the train data predicted file")                
                file_path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path:
                    # --- FIX: Safely convert to 2D & create dictionary dynamically ---
                    y_train_2d = self.y_train_rf.reshape(-1, 1) if self.y_train_rf.ndim == 1 else self.y_train_rf
                    y_train_pred_2d = self.y_train_pred_rf.reshape(-1, 1) if self.y_train_pred_rf.ndim == 1 else self.y_train_pred_rf
                    
                    train_dict = {}
                    num_refs = y_train_2d.shape[1]
                    
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        train_dict[f"Train Reference Value{col_suffix}"] = y_train_2d[:, i]
                        train_dict[f"Train Predicted Value{col_suffix}"] = y_train_pred_2d[:, i]

                    data_to_save = pd.DataFrame(train_dict)
                    data_to_save.to_excel(file_path, index=False)
                    messagebox.showinfo("Success", "Train data Predicted values successfully saved.")
                
                # ==========================================
                # 2. SAVE TEST DATA
                # ==========================================
                messagebox.showinfo("Success", "Save the test data predict file")
                file_path1 = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path1:
                    # --- FIX: Safely convert to 2D & create dictionary dynamically ---
                    y_test_2d = self.y_test_rf.reshape(-1, 1) if self.y_test_rf.ndim == 1 else self.y_test_rf
                    y_test_pred_2d = self.y_test_pred_rf.reshape(-1, 1) if self.y_test_pred_rf.ndim == 1 else self.y_test_pred_rf
                    
                    test_dict = {}
                    num_refs = y_test_2d.shape[1]
                    
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        test_dict[f"Test Reference Value{col_suffix}"] = y_test_2d[:, i]
                        test_dict[f"Test Predicted Value{col_suffix}"] = y_test_pred_2d[:, i]

                    data_to_save_test = pd.DataFrame(test_dict)
                    data_to_save_test.to_excel(file_path1, index=False)
                    messagebox.showinfo("Success", "Test data Predicted values successfully saved.")
            else:
                messagebox.showwarning("Warning", "No predicted data available to save.")
                
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred: {e}")

        ########################################### end of rf model sub tab #######################################################################

############################################################ start of decision tree ############################################
    def create_dt_tab(self):
        button_frame = tk.Frame(self.dt_tab, bg="#F0F0F0", padx=20, pady=20)
        button_frame.pack(fill=tk.BOTH, expand=True)

        hyper_frame = tk.LabelFrame(
            button_frame, text="🌳 Decision Tree Hyperparameters (Use commas)", bg="#FFFFFF", fg="#333",
            padx=15, pady=10, font=("Arial", 12, "bold"), bd=3, relief="ridge"
        )
        hyper_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        self.max_depth_var_DT = tk.StringVar(value="None, 5, 10")
        self.min_samples_split_var_DT = tk.StringVar(value="2, 5")
        self.min_samples_leaf_var_DT = tk.StringVar(value="1, 2")
        self.use_scaler_dt = tk.BooleanVar(value=False)

        for i in range(6): hyper_frame.columnconfigure(i, weight=1)

        def create_label(text, row, column, color): tk.Label(hyper_frame, text=text, bg="#FFFFFF", fg=color, font=("Arial", 10, "bold")).grid(row=row, column=column, padx=8, sticky="w")
        def create_entry(variable, row, column): tk.Entry(hyper_frame, textvariable=variable, width=15, font=("Arial", 10), bd=2, relief="solid").grid(row=row, column=column, padx=8)

        create_label("📏 Max Depth:", 0, 0, "#007BFF")
        create_entry(self.max_depth_var_DT, 0, 1)
        create_label("🔀 Min Split:", 0, 2, "#28A745")
        create_entry(self.min_samples_split_var_DT, 0, 3)
        create_label("🌿 Min Leaf:", 0, 4, "#DC3545")
        create_entry(self.min_samples_leaf_var_DT, 0, 5)

        self.scaler_checkbox_dt = tk.Checkbutton(hyper_frame, text="Use StandardScaler", variable=self.use_scaler_dt, bg="#FFFFFF", font=("Arial", 10, "bold"))
        self.scaler_checkbox_dt.grid(row=1, column=0, columnspan=2, pady=5)

        self.log_text_dt = tk.Text(hyper_frame, height=10, width=70, bg="#FAFAFA", fg="#222", font=("Courier", 10), bd=2, relief="solid", wrap="word")
        self.log_text_dt.grid(row=2, column=0, columnspan=6, pady=12, sticky="ew")

        button_subframe = tk.Frame(button_frame, bg="#F0F0F0")
        button_subframe.pack(pady=10)
        for i in range(2): button_subframe.columnconfigure(i, weight=1)

        def create_stylish_button(text, command, row, column, color, bgcolor):
            btn = tk.Button(button_subframe, text=text, command=command, width=14, font=("Arial", 10, "bold"), bg=bgcolor, fg="white", bd=3, relief="raised", activebackground=color, activeforeground="white", cursor="hand2")
            btn.grid(row=row, column=column, padx=8, pady=4, sticky="ew")
            return btn

        create_stylish_button("🌳 Train DT", self.start_decision_tree_training, 0, 0, "#007BFF", "#005A9E")
        create_stylish_button("💾 Save DT", self.save_decision_tree_model, 0, 1, "#28A745", "#218838")
        create_stylish_button("📊 Save Pred", self.save_DT_predicted_values, 1, 0, "#FFC107", "#D39E00")
        create_stylish_button("🔬 DT Test",getattr(self, "test_universal_model", lambda: None), 1, 1, "#DC3545", "#C82333")
    def start_decision_tree_training(self):
        import threading
        threading.Thread(target=self.build_dt_model).start()

    def build_dt_model(self):
        from sklearn.tree import DecisionTreeRegressor
        from sklearn.model_selection import train_test_split, GridSearchCV
        from sklearn.preprocessing import StandardScaler
        from sklearn.metrics import mean_squared_error, r2_score
        import numpy as np
        import tkinter as tk

        try:
            self.log_text_dt.delete(1.0, tk.END)
            self.log_text_dt.insert(tk.END, "🚀 Initializing DT Grid Search...\n")

            max_depth = [None if x.strip().lower()=="none" else int(x.strip()) for x in self.max_depth_var_DT.get().split(',')]
            min_split = [int(x.strip()) for x in self.min_samples_split_var_DT.get().split(',')]
            min_leaf = [int(x.strip()) for x in self.min_samples_leaf_var_DT.get().split(',')]

            X_train, X_test, self.y_train_dt, self.y_test_dt = self._split_for("Decision Tree", self.input_data, self.reference_values)

            if self.use_scaler_dt.get():
                self.scaler_dt = StandardScaler()
                X_train = self.scaler_dt.fit_transform(X_train)
                X_test = self.scaler_dt.transform(X_test)
            else:
                self.scaler_dt = None 

            param_grid = {'max_depth': max_depth, 'min_samples_split': min_split, 'min_samples_leaf': min_leaf}
            base_dt = DecisionTreeRegressor(random_state=42)

            grid = GridSearchCV(estimator=base_dt, param_grid=param_grid, cv=self._splits['Decision Tree']['cv'], n_jobs=1, scoring='neg_mean_squared_error')
            grid.fit(X_train, self.y_train_dt)

            self.dt_model = grid.best_estimator_
            
            self.y_train_pred_dt = self.dt_model.predict(X_train)
            self.y_test_pred_dt = self.dt_model.predict(X_test)

            train_r2 = r2_score(self.y_train_dt, self.y_train_pred_dt)
            test_r2 = r2_score(self.y_test_dt, self.y_test_pred_dt)
            train_rmse = np.sqrt(mean_squared_error(self.y_train_dt, self.y_train_pred_dt))
            test_rmse = np.sqrt(mean_squared_error(self.y_test_dt, self.y_test_pred_dt))

            self.log_text_dt.insert(tk.END, f"\n🏆 Best Params: {grid.best_params_}\n")
            self.log_text_dt.insert(tk.END, f"📈 Train R²: {train_r2:.4f} | Train RMSE: {train_rmse:.4f}\n")
            self.log_text_dt.insert(tk.END, f"📉 Test R²: {test_r2:.4f} | Test RMSE: {test_rmse:.4f}\n")

# --- PLOT RESULTS ---
            if hasattr(self, 'ax_model'):
                self.ax_model.clear()
                y = self.reference_values
                if self.y_train_dt.ndim > 1 and self.y_train_dt.shape[1] > 1:
                    for i in range(self.y_train_dt.shape[1]):
                        self.ax_model.scatter(self.y_train_dt[:, i], self.y_train_pred_dt[:, i], alpha=0.6, label=f"Train Target {i+1}")
                        self.ax_model.scatter(self.y_test_dt[:, i], self.y_test_pred_dt[:, i], alpha=0.6, marker='x', label=f"Test Target {i+1}")
                else:
                    self.ax_model.scatter(self.y_train_dt, self.y_train_pred_dt, color="blue", label="Train Data", alpha=0.6)
                    self.ax_model.scatter(self.y_test_dt, self.y_test_pred_dt, color="red", label="Test Data", alpha=0.6)

                min_val, max_val = y.min(), y.max()
                self.ax_model.plot([min_val, max_val], [min_val, max_val], "--", color="black", lw=2, label="Ideal Fit")
                self.ax_model.set_title("Decision Tree Prediction Performance")
                self.ax_model.legend()
                self.canvas_model.draw()

        except Exception as e:
            self.log_text_dt.insert(tk.END, f"\n❌ Error: {e}\n")


    def save_decision_tree_model(self):
        if getattr(self, 'dt_model', None) is None:
            messagebox.showwarning("Warning", "No Decision Tree model available to save.")
            return
        self._save_model_universal(
            model=self.dt_model,
            scaler=getattr(self, 'scaler_dt', None),
            model_name="Decision Tree",
            prefix='model',
            extra_fields={
                "pca_model": getattr(self, 'pca_model_dt', None),
            }
        )

    def save_DT_predicted_values(self):

        try:
            if hasattr(self, 'y_train_pred_dt') and hasattr(self, 'y_test_pred_dt'):
                
                # ==========================================
                # 1. SAVE TRAIN DATA
                # ==========================================
                messagebox.showinfo("Success", "Save the train data predicted file")
                file_path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path:
                    # --- FIX: Safely convert to 2D & create dictionary dynamically ---
                    y_train_2d = self.y_train_dt.reshape(-1, 1) if self.y_train_dt.ndim == 1 else self.y_train_dt
                    y_train_pred_2d = self.y_train_pred_dt.reshape(-1, 1) if self.y_train_pred_dt.ndim == 1 else self.y_train_pred_dt
                    
                    train_dict = {}
                    num_refs = y_train_2d.shape[1]
                    
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        train_dict[f"Actual Train{col_suffix}"] = y_train_2d[:, i]
                        train_dict[f"Predicted Train{col_suffix}"] = y_train_pred_2d[:, i]

                    data_to_save = pd.DataFrame(train_dict)
                    data_to_save.to_excel(file_path, index=False)
                    messagebox.showinfo("Success", "Train data Predicted values successfully saved.")

                # ==========================================
                # 2. SAVE TEST DATA
                # ==========================================
                messagebox.showinfo("Success", "Save the test data predict file")
                file_path1 = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
                
                if file_path1:
                    # --- FIX: Safely convert to 2D & create dictionary dynamically ---
                    y_test_2d = self.y_test_dt.reshape(-1, 1) if self.y_test_dt.ndim == 1 else self.y_test_dt
                    y_test_pred_2d = self.y_test_pred_dt.reshape(-1, 1) if self.y_test_pred_dt.ndim == 1 else self.y_test_pred_dt
                    
                    test_dict = {}
                    num_refs = y_test_2d.shape[1]
                    
                    for i in range(num_refs):
                        col_suffix = f" {i+1}" if num_refs > 1 else ""
                        test_dict[f"Actual Test{col_suffix}"] = y_test_2d[:, i]
                        test_dict[f"Predicted Test{col_suffix}"] = y_test_pred_2d[:, i]

                    data_to_save_test = pd.DataFrame(test_dict)
                    data_to_save_test.to_excel(file_path1, index=False)
                    messagebox.showinfo("Success", "Test data Predicted values successfully saved.")
            else:
                messagebox.showwarning("Warning", "No predicted data available to save.")
                
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred: {e}")
            
        ############################################################ end of decision tree ############################################
  ########################################################## start linear regression ##########################################################
    def create_linear_regression_tab(self):
        button_frame = tk.Frame(self.linear_regression_tab, bg="#F0F0F0", padx=20, pady=20)
        button_frame.pack(fill=tk.BOTH, expand=True)

        hyper_frame = tk.LabelFrame(
            button_frame, text="🔧 Linear Regression Parameters", bg="#FFFFFF", fg="#333",
            padx=15, pady=10, font=("Arial", 12, "bold"), bd=3, relief="ridge"
        )
        hyper_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        self.fit_intercept_var = tk.BooleanVar(value=True)
        self.copy_X_var = tk.BooleanVar(value=True)
        self.positive_var = tk.BooleanVar(value=False)

        for i in range(4): hyper_frame.columnconfigure(i, weight=1)

        def create_checkbox(text, variable, row, column, color):
            return tk.Checkbutton(hyper_frame, text=text, variable=variable, bg="#FFFFFF", font=("Arial", 10, "bold"), activebackground="#E6E6E6", fg=color).grid(row=row, column=column, padx=8, pady=4, sticky="w")

        create_checkbox("📐 Fit Intercept", self.fit_intercept_var, 0, 0, "#007BFF")
        create_checkbox("📋 Copy X", self.copy_X_var, 0, 1, "#FFC107")
        create_checkbox("➕ Positive Coefficients", self.positive_var, 0, 2, "#DC3545")

        self.linear_regression_log_text = tk.Text(hyper_frame, height=10, width=70, bg="#FAFAFA", fg="#222", font=("Courier", 10), bd=2, relief="solid", wrap="word")
        self.linear_regression_log_text.grid(row=1, column=0, columnspan=4, pady=12, sticky="ew")

        button_subframe = tk.Frame(button_frame, bg="#F0F0F0")
        button_subframe.pack(pady=10)

        def create_stylish_button(text, command, row, column, color, bgcolor):
            btn = tk.Button(button_subframe, text=text, command=command, width=14, font=("Arial", 10, "bold"), bg=bgcolor, fg="white", bd=3, relief="raised", activebackground=color, activeforeground="white", cursor="hand2")
            btn.grid(row=row, column=column, padx=8, pady=4, sticky="ew")
            return btn

        create_stylish_button("📈 Train Model", self.train_linear_regression, 0, 0, "#007BFF", "#005A9E")
        create_stylish_button("💾 Save Model", self.save_linear_regression_model, 0, 1, "#28A745", "#218838")
        create_stylish_button("📊 Save Prediction", self.save_LR_predicted_values, 1, 0, "#FFC107", "#D39E00")
        create_stylish_button("📝 Test Model",getattr(self, "test_universal_model", lambda: None), 1, 1, "#DC3545", "#C82333")

    def train_linear_regression(self):
        import threading
        threading.Thread(target=self.build_lr_model).start()

    def build_lr_model(self):
        from sklearn.linear_model import LinearRegression
        from sklearn.metrics import mean_squared_error, r2_score
        import numpy as np
        import tkinter as tk

        try:
            self.linear_regression_log_text.delete(1.0, tk.END)
            self.linear_regression_log_text.insert(tk.END, "⚙ Training Linear Regression Model...\n")
            
            # Using Full Data as requested in your original Linear Regression Logic
            X = self.input_data
            y = self.reference_values

            self.linear_regression_model = LinearRegression(
                fit_intercept=self.fit_intercept_var.get(),
                copy_X=self.copy_X_var.get(),
                positive=self.positive_var.get()
            )
            
            self.linear_regression_model.fit(X, y)
            preds = self.linear_regression_model.predict(X)
            
            r2 = r2_score(y, preds)
            rmse = np.sqrt(mean_squared_error(y, preds))

            self.linear_regression_log_text.insert(tk.END, "✅ Training completed!\n")
            self.linear_regression_log_text.insert(tk.END, f"📊 Full Data R² Score: {r2:.4f}\n")
            self.linear_regression_log_text.insert(tk.END, f"📉 Full Data RMSE: {rmse:.4f}\n")

            # Grouped cross-validation: the calibration fit alone says little about new samples
            from sklearn.base import clone
            Xa, ya = np.asarray(X), np.asarray(y)
            ids = self._sample_ids_for(Xa)
            groups, basis = va.make_groups(ids, ya)
            folds = va.group_cv(groups, 5)
            cv_pred = cross_val_predict(clone(self.linear_regression_model), Xa, ya, cv=folds)
            cv_rep = va.regression_report(ya, cv_pred, ids)
            if not hasattr(self, "_splits"):
                self._splits = {}
            self._splits["Linear Regression"] = dict(basis=basis, method="none (all data used for calibration)", cv=folds,
                                                     groups_train=groups, X_train=Xa, X_test=None, y_train=ya, y_test=None,
                                                     ids_train=ids, ids_test=None, cv_report=cv_rep,
                                                     recipe=_copy_recipe(getattr(self, "recipe", None), Xa.shape[1]))
            self.linear_regression_log_text.insert(
                tk.END, "📋 Grouped CV: " + "  ".join(f"R² {r['r2']:.4f}, RMSECV {r['rmsep']:.4f}" for r in cv_rep)
                + f"\n   (samples kept together by: {basis})\n")

# --- PLOT RESULTS ---
            if hasattr(self, 'ax_model'):
                self.ax_model.clear()
                if y.ndim > 1 and y.shape[1] > 1:
                    for i in range(y.shape[1]): 
                        self.ax_model.scatter(y[:, i], preds[:, i], alpha=0.6, label=f"Target {i+1}")
                else: 
                    self.ax_model.scatter(y, preds, color="blue", label="Predictions", alpha=0.6)

                min_val, max_val = y.min(), y.max()
                self.ax_model.plot([min_val, max_val], [min_val, max_val], "--", color="black", lw=2, label="Ideal Fit")
                self.ax_model.set_title("Linear Regression Performance")
                self.ax_model.legend()
                self.canvas_model.draw()

        except Exception as e:
            self.linear_regression_log_text.insert(tk.END, f"❌ Error: {str(e)}\n")

    def save_linear_regression_model(self):
        if getattr(self, 'linear_regression_model', None) is None:
            messagebox.showwarning("Warning", "No Linear Regression model available to save.")
            return
        self._save_model_universal(
            model=self.linear_regression_model,
            scaler=getattr(self, 'scaler_lr', None),
            model_name="Linear Regression",
            prefix='model',
            extra_fields={
                "pca_model": getattr(self, 'pca_model_lr', None),
            }
        )

    def save_LR_predicted_values(self):

        if not hasattr(self, 'linear_regression_model'):
            if hasattr(self, 'linear_regression_log_text'):
                self.linear_regression_log_text.insert(tk.END, "❌ No trained model found. Please train first.\n")
            else:
                messagebox.showwarning("Warning", "No trained model found. Please train first.")
            return

        try:
            # ==========================================
            # 1. SAVE FULL DATASET PREDICTIONS
            # ==========================================
            messagebox.showinfo("Success", "Save the predicted data file")
            file_path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
            
            if file_path:
                # Generate predictions for the entire input dataset
                predictions = self.linear_regression_model.predict(self.input_data)
                
                # --- FIX: Safely convert to 2D & create dictionary dynamically ---
                y_actual_2d = self.reference_values.reshape(-1, 1) if self.reference_values.ndim == 1 else self.reference_values
                y_pred_2d = predictions.reshape(-1, 1) if predictions.ndim == 1 else predictions
                
                pred_dict = {}
                num_refs = y_actual_2d.shape[1]
                
                # Dynamically create columns based on how many references exist
                for i in range(num_refs):
                    col_suffix = f" {i+1}" if num_refs > 1 else ""
                    pred_dict[f"Actual Value{col_suffix}"] = y_actual_2d[:, i]
                    pred_dict[f"Predicted Value{col_suffix}"] = y_pred_2d[:, i]

                # Combine and Save
                data_to_save = pd.DataFrame(pred_dict)
                data_to_save.to_excel(file_path, index=False)
                
                if hasattr(self, 'linear_regression_log_text'):
                    self.linear_regression_log_text.insert(tk.END, f"📊 Predictions successfully saved to: {file_path}\n")
                messagebox.showinfo("Success", "Predicted values successfully saved.")
                
        except Exception as e:
            traceback.print_exc()
            if hasattr(self, 'linear_regression_log_text'):
                self.linear_regression_log_text.insert(tk.END, f"❌ Error saving predictions: {str(e)}\n")
            messagebox.showerror("Error", f"An error occurred: {e}")

            ################################################ end of linear_regression tab ##########################

################################################### end of all model tab #############################################

###################################### data_visualization_tab ##################################################################


def _copy_recipe(recipe, n_columns=None):
    """Snapshot of the processing recipe at training time (a recipe-less session cannot be replayed)."""
    import copy
    if recipe is None:
        r = pr.new_recipe(n_columns or 0)
        r["complete"] = False
        r["notes"].append("Data was not loaded through Load Data, so preprocessing was not recorded.")
        return r
    return copy.deepcopy(recipe)


def write_report_pdf(path, title, text):
    """Model report as a corporate SpectraFind PDF (core/brand_pdf.py)."""
    from core import brand_pdf
    brand_pdf.text_report(path, title, text, kind="MOD")


def _wavelength_list(w):
    try:
        return None if w is None else np.asarray(w, dtype=float).ravel().tolist()
    except (TypeError, ValueError):
        return None

