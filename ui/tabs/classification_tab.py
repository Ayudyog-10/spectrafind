# ui/tabs/classification_tab.py
# ═══════════════════════════════════════════════════════════════
# ClassificationTabMixin: Classification tab UI and all
# classification model methods (SIMCA, LDA, SVC, RF, XGB, etc.)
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
from sklearn.metrics import accuracy_score, r2_score, mean_squared_error
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.preprocessing import StandardScaler, LabelEncoder, OrdinalEncoder
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.multioutput import MultiOutputClassifier
from xgboost import XGBClassifier
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from sklearn.decomposition import PCA
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

from config.settings import get_asset_path


from core.models import SIMCAClassifier as _CoreSIMCAClassifier
from core.models import DDSIMCAClassifier as _DDSIMCAClassifier

class ClassificationTabMixin:
    """Mixin providing create_classification_tab() and all classification methods."""

    def create_classification_tab(self):
        # =====================================================
        # 🎨 STYLES
        # =====================================================
        BG_MAIN = "#f4f6f9"
        TEXT_COLOR = "#2c3e50"
        ACCENT_COLOR = "#004b87"
        FONT_BOLD = ("Segoe UI", 10, "bold")
        FONT_MAIN = ("Segoe UI", 9)

        # MAIN CONTAINERS
        main_frame = tk.Frame(self.tab_classification, bg="#EAEAEA", padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(0, weight=6, minsize=460) # Left controls (minsize: the plot's natural width squeezed it)
        main_frame.grid_columnconfigure(1, weight=1) # Right plot

        # =====================================================
        # 📂 LEFT PANEL: TWO INDEPENDENTLY SCROLLABLE FRAMES
        # =====================================================
        left_outer_frame = tk.Frame(main_frame, bg="#EAEAEA")
        left_outer_frame.grid(row=0, column=0, sticky='nswe', padx=5, pady=5)
        left_outer_frame.grid_rowconfigure(0, weight=7)  # Preprocessing (top) — 70%
        left_outer_frame.grid_rowconfigure(1, weight=0)  # Separator
        left_outer_frame.grid_rowconfigure(2, weight=3)  # Model Setup (bottom) — 30%
        left_outer_frame.grid_columnconfigure(0, weight=1)

        # ── Helper: create a scrollable frame ──
        def _make_scrollable(parent, row):
            outer = tk.Frame(parent, bg="#EAEAEA")
            outer.grid(row=row, column=0, sticky='nswe', pady=(0, 3 if row == 0 else 0))
            outer.grid_rowconfigure(0, weight=1)
            outer.grid_columnconfigure(0, weight=1)

            canvas = tk.Canvas(outer, bg=BG_MAIN, highlightthickness=0)
            scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
            inner_frame = tk.Frame(canvas, bg=BG_MAIN, padx=10, pady=10)

            canvas.create_window((0, 0), window=inner_frame, anchor="nw", tags="inner")
            canvas.configure(yscrollcommand=scrollbar.set)
            canvas.grid(row=0, column=0, sticky="nswe")
            scrollbar.grid(row=0, column=1, sticky="ns")

            def _on_frame_cfg(e):
                canvas.configure(scrollregion=canvas.bbox("all"))
            inner_frame.bind("<Configure>", _on_frame_cfg)

            def _on_canvas_cfg(e):
                canvas.itemconfig("inner", width=e.width)
            canvas.bind("<Configure>", _on_canvas_cfg)

            # Mouse scroll — only when hovering this specific canvas
            def _on_mousewheel(e):
                if canvas.yview() == (0.0, 1.0):
                    return
                if hasattr(e, 'delta') and e.delta != 0:
                    direction = -1 if e.delta > 0 else 1
                    canvas.yview_scroll(direction, "units")
                elif hasattr(e, 'num'):
                    if e.num == 4: canvas.yview_scroll(-1, "units")
                    elif e.num == 5: canvas.yview_scroll(1, "units")

            def _bind(e):
                canvas.bind_all("<MouseWheel>", _on_mousewheel)
                canvas.bind_all("<Button-4>", _on_mousewheel)
                canvas.bind_all("<Button-5>", _on_mousewheel)

            def _unbind(e):
                canvas.unbind_all("<MouseWheel>")
                canvas.unbind_all("<Button-4>")
                canvas.unbind_all("<Button-5>")

            canvas.bind('<Enter>', _bind)
            canvas.bind('<Leave>', _unbind)
            inner_frame.bind('<Enter>', _bind)
            inner_frame.bind('<Leave>', _unbind)

            return canvas, inner_frame

        # ── Frame 1: Preprocessing Pipeline (top) ──
        self.clf_canvas, self.clf_preprocess_frame = _make_scrollable(left_outer_frame, 0)

        # ── Visible partition line ──
        separator = tk.Frame(left_outer_frame, bg="#004b87", height=3, cursor="sb_v_double_arrow")
        separator.grid(row=1, column=0, sticky='we', padx=5, pady=4)

        # ── Frame 2: Model Setup (bottom) ──
        self.clf_model_canvas, self.controls_frame = _make_scrollable(left_outer_frame, 2)

        # =====================================================
        # ⚙️ PREPROCESSING PIPELINE & WAVELENGTH PARTITIONS
        # =====================================================
        pipeline_container_clf = tk.Frame(self.clf_preprocess_frame, bg="#f4f6f9")
        pipeline_container_clf.pack(fill=tk.X, pady=(0, 10))
        self._build_preprocessing_pipeline_section(pipeline_container_clf, 'clf')

        # 2. 🧠 MODEL SETUP FRAME (SIDE-BY-SIDE LAYOUT)
        # ---------------------------------------------------------
        model_frame = tk.LabelFrame(
            self.controls_frame, 
            text=" 🧠 Model Setup ", 
            bg=BG_MAIN, fg=TEXT_COLOR, font=("Segoe UI", 11, "bold"), 
            padx=10, pady=10, bd=1, relief="solid"
        )
        model_frame.pack(fill=tk.X, pady=10)

        # Configure columns inside model_frame: Column 0 for Inputs, Column 1 for Buttons
        model_frame.grid_columnconfigure(0, weight=3) # Left side gets more space
        model_frame.grid_columnconfigure(1, weight=2) # Right side for buttons
        model_frame.grid_rowconfigure(0, weight=1)

        # ====== LEFT SIDE: INPUTS ======
        left_inputs_frame = tk.Frame(model_frame, bg=BG_MAIN)
        left_inputs_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        # --- Model Dropdown ---
        top_model_frame = tk.Frame(left_inputs_frame, bg=BG_MAIN)
        top_model_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.model_var = tk.StringVar(value="SVC")
        tk.Label(top_model_frame, text="🔍 Select Model:", font=FONT_BOLD, bg=BG_MAIN, fg=TEXT_COLOR).pack(side=tk.LEFT, padx=(0,10))
        
        # ADDED KNN to dropdown
        model_options = ["SIMCA", "DD-SIMCA (identification)", "LDA", "SVC", "Random Forest", "XGBoost", "Logistic Regression", "KNN"]
        model_dropdown = ttk.Combobox(top_model_frame, textvariable=self.model_var, values=model_options, state="readonly", width=18, font=("Segoe UI", 10))
        model_dropdown.pack(side=tk.LEFT)
        model_dropdown.bind("<<ComboboxSelected>>", self.toggle_model_inputs)

        # --- Hyperparameter Widgets ---
        self.hyperparam_frame = tk.Frame(left_inputs_frame, bg="#FFFFFF", padx=10, pady=10, bd=1, relief="solid")
        self.hyperparam_frame.pack(fill=tk.BOTH, expand=True, pady=(5, 5))
        
        self.lbl_components = tk.Label(self.hyperparam_frame, text="🧮 Model Components:", bg="#FFFFFF", font=FONT_MAIN)
        self.n_components_classification = ttk.Entry(self.hyperparam_frame, width=12)

        self.kernel_var_classification = tk.StringVar(value="rbf")
        self.c_var_classification = tk.DoubleVar(value=1.0)
        self.svc_kernel_label = tk.Label(self.hyperparam_frame, text="🧬 Kernel:", bg="#FFFFFF", font=FONT_MAIN)
        self.svc_kernel_combo = ttk.Combobox(self.hyperparam_frame, textvariable=self.kernel_var_classification, values=["linear", "poly", "rbf", "sigmoid"], state="readonly", width=10)
        self.svc_c_label = tk.Label(self.hyperparam_frame, text="🎛️ C Value:", bg="#FFFFFF", font=FONT_MAIN)
        self.svc_c_entry = ttk.Entry(self.hyperparam_frame, textvariable=self.c_var_classification, width=12)

        self.rf_n_estimators_var = tk.IntVar(value=100)
        self.rf_max_depth_var = tk.StringVar(value="None")
        self.lbl_rf_n_est = tk.Label(self.hyperparam_frame, text="🌳 Estimators:", bg="#FFFFFF", font=FONT_MAIN)
        self.ent_rf_n_est = ttk.Entry(self.hyperparam_frame, textvariable=self.rf_n_estimators_var, width=12)
        self.lbl_rf_depth = tk.Label(self.hyperparam_frame, text="📏 Max Depth:", bg="#FFFFFF", font=FONT_MAIN)
        self.ent_rf_depth = ttk.Entry(self.hyperparam_frame, textvariable=self.rf_max_depth_var, width=12)

        self.xgb_n_estimators_var = tk.IntVar(value=100)
        self.xgb_lr_var = tk.DoubleVar(value=0.1)
        self.lbl_xgb_n_est = tk.Label(self.hyperparam_frame, text="🚀 Estimators:", bg="#FFFFFF", font=FONT_MAIN)
        self.ent_xgb_n_est = ttk.Entry(self.hyperparam_frame, textvariable=self.xgb_n_estimators_var, width=12)
        self.lbl_xgb_lr = tk.Label(self.hyperparam_frame, text="📉 L-Rate:", bg="#FFFFFF", font=FONT_MAIN)
        self.ent_xgb_lr = ttk.Entry(self.hyperparam_frame, textvariable=self.xgb_lr_var, width=12)

        self.lr_c_var = tk.DoubleVar(value=1.0)
        self.lr_max_iter_var = tk.IntVar(value=100)
        self.lbl_lr_c = tk.Label(self.hyperparam_frame, text="⚖️ C Value:", bg="#FFFFFF", font=FONT_MAIN)
        self.ent_lr_c = ttk.Entry(self.hyperparam_frame, textvariable=self.lr_c_var, width=12)
        self.lbl_lr_iter = tk.Label(self.hyperparam_frame, text="🔄 Max Iter:", bg="#FFFFFF", font=FONT_MAIN)
        self.ent_lr_iter = ttk.Entry(self.hyperparam_frame, textvariable=self.lr_max_iter_var, width=12)
        
        # --- NEW KNN WIDGETS ---
        self.knn_n_neighbors_var_clf = tk.IntVar(value=5)
        self.knn_weights_var_clf = tk.StringVar(value="uniform")
        self.knn_p_var_clf = tk.IntVar(value=2)
        
        self.lbl_knn_n = tk.Label(self.hyperparam_frame, text="👥 Neighbors (K):", bg="#FFFFFF", font=FONT_MAIN)
        self.ent_knn_n = ttk.Entry(self.hyperparam_frame, textvariable=self.knn_n_neighbors_var_clf, width=12)
        self.lbl_knn_w = tk.Label(self.hyperparam_frame, text="⚖️ Weights:", bg="#FFFFFF", font=FONT_MAIN)
        self.cmb_knn_w = ttk.Combobox(self.hyperparam_frame, textvariable=self.knn_weights_var_clf, values=["uniform", "distance"], state="readonly", width=10)
        self.lbl_knn_p = tk.Label(self.hyperparam_frame, text="📏 Distance (p):", bg="#FFFFFF", font=FONT_MAIN)
        self.ent_knn_p = ttk.Entry(self.hyperparam_frame, textvariable=self.knn_p_var_clf, width=12)

        # ====== RIGHT SIDE: ACTION BUTTONS ======
        actions_frame = tk.Frame(model_frame, bg=BG_MAIN)
        actions_frame.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        # Center buttons vertically inside the right column
        actions_frame.grid_columnconfigure(0, weight=1)
        actions_frame.grid_rowconfigure(0, weight=1) # Spacing above
        actions_frame.grid_rowconfigure(4, weight=1) # Spacing below

        main_btn_opts = {"bg": ACCENT_COLOR, "fg": "white", "font": FONT_BOLD, "relief": "flat", "bd": 0, "pady": 10}
        
        tk.Button(actions_frame, text="▶ Train Model", command=self.train_model, **main_btn_opts).grid(row=1, column=0, sticky="ew", pady=(0,5))
        tk.Button(actions_frame, text="💾 Save Model", command=self.save_classification_model, **main_btn_opts).grid(row=2, column=0, sticky="ew", pady=5)
        tk.Button(actions_frame, text="🧪 Test Model", command=self.test_universal_model, **main_btn_opts).grid(row=3, column=0, sticky="ew", pady=(5,0))

        self.toggle_model_inputs()

        # =========================================================
        # 📈 RIGHT PANEL: PLOT
        # =========================================================
        plot_frame = tk.Frame(main_frame, bg="#FFFFFF", bd=2, relief="ridge")
        plot_frame.grid(row=0, column=1, sticky='nswe', padx=5, pady=5)

        self.plot_canvas_classification = tk.Frame(plot_frame, bd=2, relief="sunken", bg="#FFFFFF")
        self.plot_canvas_classification.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.fig_classification, self.ax_classification = plt.subplots(figsize=(8, 10))
        self.ax_classification.set_xlabel('Predicted Label', color="#007BFF", fontsize=10)
        self.ax_classification.set_ylabel('True Label', color="#28A745", fontsize=10)

        self.toolbar_frame_classification = tk.Frame(self.plot_canvas_classification, bg="#F5F5F5")
        self.toolbar_frame_classification.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.canvas_classification = FigureCanvasTkAgg(self.fig_classification, master=self.plot_canvas_classification)
        self.canvas_classification.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self.toolbar_classification = NavigationToolbar2Tk(self.canvas_classification, self.toolbar_frame_classification)
        self.toolbar_classification.update()
        self.canvas_classification.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def toggle_model_inputs(self, event=None):
        """Dynamically shows model hyperparameters based on selections."""
        for widget in [
            self.lbl_components, self.n_components_classification,
            self.svc_kernel_label, self.svc_kernel_combo, self.svc_c_label, self.svc_c_entry,
            self.lbl_rf_n_est, self.ent_rf_n_est, self.lbl_rf_depth, self.ent_rf_depth,
            self.lbl_xgb_n_est, self.ent_xgb_n_est, self.lbl_xgb_lr, self.ent_xgb_lr,
            self.lbl_lr_c, self.ent_lr_c, self.lbl_lr_iter, self.ent_lr_iter,
            self.lbl_knn_n, self.ent_knn_n, self.lbl_knn_w, self.cmb_knn_w, self.lbl_knn_p, self.ent_knn_p # Added KNN
        ]:
            widget.grid_remove()
            
        selected_model = self.model_var.get()
        
        if selected_model in ["SIMCA", "LDA", "DD-SIMCA (identification)"]:
            self.lbl_components.grid(row=1, column=0, padx=5, pady=5, sticky="w")
            self.n_components_classification.grid(row=1, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
        elif selected_model == "SVC":
            self.svc_kernel_label.grid(row=1, column=0, padx=5, pady=5, sticky="w")
            self.svc_kernel_combo.grid(row=1, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
            self.svc_c_label.grid(row=2, column=0, padx=5, pady=5, sticky="w")
            self.svc_c_entry.grid(row=2, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
        elif selected_model == "Random Forest":
            self.lbl_rf_n_est.grid(row=1, column=0, padx=5, pady=5, sticky="w")
            self.ent_rf_n_est.grid(row=1, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
            self.lbl_rf_depth.grid(row=2, column=0, padx=5, pady=5, sticky="w")
            self.ent_rf_depth.grid(row=2, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
        elif selected_model == "XGBoost":
            self.lbl_xgb_n_est.grid(row=1, column=0, padx=5, pady=5, sticky="w")
            self.ent_xgb_n_est.grid(row=1, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
            self.lbl_xgb_lr.grid(row=2, column=0, padx=5, pady=5, sticky="w")
            self.ent_xgb_lr.grid(row=2, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
        elif selected_model == "Logistic Regression":
            self.lbl_lr_c.grid(row=1, column=0, padx=5, pady=5, sticky="w")
            self.ent_lr_c.grid(row=1, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
            self.lbl_lr_iter.grid(row=2, column=0, padx=5, pady=5, sticky="w")
            self.ent_lr_iter.grid(row=2, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
        elif selected_model == "KNN":
            self.lbl_knn_n.grid(row=1, column=0, padx=5, pady=5, sticky="w")
            self.ent_knn_n.grid(row=1, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
            self.lbl_knn_w.grid(row=2, column=0, padx=5, pady=5, sticky="w")
            self.cmb_knn_w.grid(row=2, column=1, columnspan=4, padx=5, pady=5, sticky="ew")
            self.lbl_knn_p.grid(row=3, column=0, padx=5, pady=5, sticky="w")
            self.ent_knn_p.grid(row=3, column=1, columnspan=4, padx=5, pady=5, sticky="ew")

    # CLASSIFICATION model function 
    def train_model(self):  
        try:
            # Get the selected model from dropdown
            selected_model = self.model_var.get()

            # Convert continuous reference values to discrete strings
            # This forces scikit-learn to treat "96.5" as a category name instead of a math number
            discrete_labels = self.reference_values.astype(str)

            # Split the data into training and testing sets
            # (No stratify here is perfect, as stratify crashes on 2D multi-target arrays)
            X_train, X_test, y_train, y_test = self._split_for(
                "Classification", self.input_data, discrete_labels, 0.2, fallback="rows")

            # Route to the correct model function
            if selected_model == "SIMCA":
                self.simca_classification(X_train, X_test, y_train, y_test)
            elif selected_model == "DD-SIMCA (identification)":
                self.ddsimca_classification(X_train, X_test, y_train, y_test)
            elif selected_model == "LDA":
                self.lda_classification(X_train, X_test, y_train, y_test)
            elif selected_model == "SVC":
                self.svc_classification(X_train, X_test, y_train, y_test)
            elif selected_model == "Random Forest":
                self.rf_classification(X_train, X_test, y_train, y_test)
            elif selected_model == "XGBoost":
                self.xgb_classification(X_train, X_test, y_train, y_test)
            elif selected_model == "Logistic Regression":
                self.logreg_classification(X_train, X_test, y_train, y_test)
            elif selected_model == "KNN":
                self.knn_classification(X_train, X_test, y_train, y_test) # Added KNN routing
            else:
                messagebox.showerror("Error", "Unknown model selected.")

        except Exception as e:
            # Error handling with informative message
            messagebox.showerror("Error", f"An error occurred during model training:\n{e}")

    def save_classification_model(self):
        if getattr(self, 'model_classification', None) is None:
            messagebox.showwarning("Warning", "No trained classification model available to save.")
            return
        self._save_model_universal(
            model=self.model_classification,
            scaler=getattr(self, 'scaler_classification', None),
            model_name="Classification",
            prefix='clf',
            extra_fields={
                "task_type": "Classification",
                "algorithm": self.model_var.get() if hasattr(self, 'model_var') else "Unknown",
                "label_encoder": getattr(self, 'label_encoder', None),
            }
        )
    def display_classification_results(self, X_test, y_test, y_pred, title):

        if y_test.ndim > 1 and y_test.shape[1] > 1:
            self.classification_acc = np.mean(np.all(np.array(y_test) == np.array(y_pred), axis=1))
        else:
            self.classification_acc = accuracy_score(y_test, y_pred)

        # --- PREPARE DATA FOR 2D SCATTER PLOT ---
        if X_test.shape[1] > 2:
            pca = PCA(n_components=2)
            X_plot = pca.fit_transform(X_test)
            x_label, y_label = "PC1", "PC2"
        else:
            X_plot = X_test
            x_label, y_label = "Feature 1", "Feature 2"

        self.ax_classification.clear()

        # Safely flatten 2D labels into 1D composite strings for plotting colors
        y_test_str = np.array(y_test).astype(str)
        y_pred_str = np.array(y_pred).astype(str)
        
        if y_test_str.ndim > 1 and y_test_str.shape[1] > 1:
            y_test_plot = np.array([" | ".join(row) for row in y_test_str])
            y_pred_plot = np.array([" | ".join(row) for row in y_pred_str])
        else:
            y_test_plot = y_test_str.flatten()
            y_pred_plot = y_pred_str.flatten()

        le = LabelEncoder()
        le.fit(np.concatenate((y_test_plot, y_pred_plot)))
        num_classes = len(le.classes_)
        
        y_test_colors = le.transform(y_test_plot)
        pred_colors = le.transform(y_pred_plot)

        cmap = plt.get_cmap("tab10", max(num_classes, 2))

        # Plot True labels
        self.ax_classification.scatter(
            X_plot[:, 0], X_plot[:, 1], 
            c=y_test_colors, cmap=cmap, 
            marker="x", edgecolor="k", s=80, alpha=0.4
        )
        
        # Plot Predicted labels
        self.ax_classification.scatter(
            X_plot[:, 0], X_plot[:, 1], 
            c=pred_colors, cmap=cmap, 
            marker="o", edgecolor="k", s=50, alpha=0.9
        )

        self.ax_classification.set_title(f"{title} Classification (Accuracy: {self.classification_acc*100:.2f}%)", color="black", pad=15)
        self.ax_classification.set_xlabel(x_label, color="black", fontsize=10)
        self.ax_classification.set_ylabel(y_label, color="black", fontsize=10)
        self.ax_classification.grid(True, linestyle="--", alpha=0.5)
        
        custom_lines = [
            Line2D([0], [0], marker='o', color='w', markerfacecolor='gray', markeredgecolor='k', markersize=8, label='Predicted'),
            Line2D([0], [0], marker='x', color='w', markeredgecolor='gray', markersize=10, label='True Label')
        ]
        self.ax_classification.legend(handles=custom_lines, loc='best')

        self.canvas_classification.draw()
        messagebox.showinfo("Training Complete", f"{title} model trained successfully!\n\nAccuracy: {self.classification_acc*100:.2f}%")

    # ==========================================================
    # CUSTOM SIMCA CLASSIFIER WRAPPER
    # ==========================================================
    # Defined in core/models.py so saved model files can name it safely
    SIMCAClassifier = _CoreSIMCAClassifier

    # ==========================================================
    # CLASSIFICATION ALGORITHMS
    # ==========================================================
    def simca_classification(self, X_train, X_test, y_train, y_test):

        try:
            n_comp = int(self.n_components_classification.get())
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid integer for SIMCA Components.")
            return

        self.scaler_classification = StandardScaler()
        X_train_scaled = self.scaler_classification.fit_transform(X_train)
        X_test_scaled = self.scaler_classification.transform(X_test)
        self.label_encoder = None

        base_model = self.SIMCAClassifier(n_components=n_comp)
        
        if y_train.ndim > 1 and y_train.shape[1] > 1:
            self.model_classification = MultiOutputClassifier(base_model)
        else:
            self.model_classification = base_model

        self.model_classification.fit(X_train_scaled, y_train)

        y_pred = self.model_classification.predict(X_test_scaled)
        self.display_classification_results(X_test_scaled, y_test, y_pred, "SIMCA")

    def ddsimca_classification(self, X_train, X_test, y_train, y_test):
        """DD-SIMCA identification: each class accepts or rejects; unknown materials are 'Not identified'."""
        try:
            n_comp = int(self.n_components_classification.get())
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid integer for DD-SIMCA Components.")
            return
        if np.asarray(y_train).ndim > 1 and np.asarray(y_train).shape[1] > 1:
            messagebox.showerror("Error", "DD-SIMCA identification uses one reference (class) column.")
            return
        self.scaler_classification = StandardScaler()
        X_train_scaled = self.scaler_classification.fit_transform(X_train)
        X_test_scaled = self.scaler_classification.transform(X_test)
        self.label_encoder = None
        self.model_classification = _DDSIMCAClassifier(n_components=n_comp, alpha=0.05)
        self.model_classification.fit(X_train_scaled, np.asarray(y_train).ravel())
        y_pred = self.model_classification.predict(X_test_scaled)
        self.display_classification_results(X_test_scaled, np.asarray(y_test).ravel(), y_pred, "DD-SIMCA")

    def lda_classification(self, X_train, X_test, y_train, y_test):

        self.scaler_classification = StandardScaler()
        X_train_scaled = self.scaler_classification.fit_transform(X_train)
        X_test_scaled = self.scaler_classification.transform(X_test)
        self.label_encoder = None

        try:
            n_comp_str = self.n_components_classification.get()
            n_comp = int(n_comp_str) if n_comp_str else None
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid integer for Components, or leave empty.")
            return

        base_model = LinearDiscriminantAnalysis(n_components=n_comp)
        
        if y_train.ndim > 1 and y_train.shape[1] > 1:
            self.model_classification = MultiOutputClassifier(base_model)
        else:
            self.model_classification = base_model

        self.model_classification.fit(X_train_scaled, y_train)

        y_pred = self.model_classification.predict(X_test_scaled)
        self.display_classification_results(X_test_scaled, y_test, y_pred, "LDA")

    def svc_classification(self, X_train, X_test, y_train, y_test):

        self.scaler_classification = StandardScaler()
        X_train_scaled = self.scaler_classification.fit_transform(X_train)
        X_test_scaled = self.scaler_classification.transform(X_test)
        self.label_encoder = None

        try:
            kernel = self.kernel_var_classification.get()
            c_value = float(self.c_var_classification.get())
        except ValueError:
            messagebox.showerror("Error", "C value must be a valid number.")
            return

        base_model = SVC(kernel=kernel, C=c_value, random_state=42)
        
        if y_train.ndim > 1 and y_train.shape[1] > 1:
            self.model_classification = MultiOutputClassifier(base_model)
        else:
            self.model_classification = base_model

        self.model_classification.fit(X_train_scaled, y_train)

        y_pred = self.model_classification.predict(X_test_scaled)
        self.display_classification_results(X_test_scaled, y_test, y_pred, "SVC")

    def rf_classification(self, X_train, X_test, y_train, y_test):

        self.scaler_classification = StandardScaler()
        X_train_scaled = self.scaler_classification.fit_transform(X_train)
        X_test_scaled = self.scaler_classification.transform(X_test)
        self.label_encoder = None

        try:
            n_estimators = int(self.rf_n_estimators_var.get())
            depth_str = self.rf_max_depth_var.get().strip().lower()
            max_depth = None if depth_str in ["", "none", "null"] else int(depth_str)
        except ValueError:
            messagebox.showerror("Error", "Invalid inputs for Random Forest parameters.")
            return

        self.model_classification = RandomForestClassifier(n_estimators=n_estimators, max_depth=max_depth, random_state=42)
        self.model_classification.fit(X_train_scaled, y_train)

        y_pred = self.model_classification.predict(X_test_scaled)
        self.display_classification_results(X_test_scaled, y_test, y_pred, "Random Forest")

    def xgb_classification(self, X_train, X_test, y_train, y_test):
        from xgboost import XGBClassifier
        from sklearn.preprocessing import StandardScaler, OrdinalEncoder
        from sklearn.multioutput import MultiOutputClassifier
        import numpy as np
        from tkinter import messagebox

        self.scaler_classification = StandardScaler()
        X_train_scaled = self.scaler_classification.fit_transform(X_train)
        X_test_scaled = self.scaler_classification.transform(X_test)

        y_train_2d = y_train.reshape(-1, 1) if y_train.ndim == 1 else y_train
        y_test_2d = y_test.reshape(-1, 1) if y_test.ndim == 1 else y_test

        self.label_encoder = OrdinalEncoder()
        y_train_encoded = self.label_encoder.fit_transform(y_train_2d).astype(int)
        y_test_encoded = self.label_encoder.transform(y_test_2d).astype(int)

        if y_train.ndim == 1:
            y_train_encoded = y_train_encoded.flatten()
            y_test_encoded = y_test_encoded.flatten()

        try:
            n_estimators = int(self.xgb_n_estimators_var.get())
            learning_rate = float(self.xgb_lr_var.get())
        except ValueError:
            messagebox.showerror("Error", "Invalid inputs for XGBoost parameters.")
            return

        base_model = XGBClassifier(n_estimators=n_estimators, learning_rate=learning_rate, random_state=42, eval_metric='mlogloss')
        
        if y_train.ndim > 1 and y_train.shape[1] > 1:
            self.model_classification = MultiOutputClassifier(base_model)
        else:
            self.model_classification = base_model

        self.model_classification.fit(X_train_scaled, y_train_encoded)

        y_pred_encoded = self.model_classification.predict(X_test_scaled)
        
        y_pred_encoded_2d = y_pred_encoded.reshape(-1, 1) if y_pred_encoded.ndim == 1 else y_pred_encoded
        y_pred = self.label_encoder.inverse_transform(y_pred_encoded_2d)
        
        if y_test.ndim == 1:
            y_pred = y_pred.flatten()

        self.display_classification_results(X_test_scaled, y_test, y_pred, "XGBoost")
        
    def logreg_classification(self, X_train, X_test, y_train, y_test):

        self.scaler_classification = StandardScaler()
        X_train_scaled = self.scaler_classification.fit_transform(X_train)
        X_test_scaled = self.scaler_classification.transform(X_test)
        self.label_encoder = None

        try:
            c_value = float(self.lr_c_var.get())
            max_iter = int(self.lr_max_iter_var.get())
        except ValueError:
            messagebox.showerror("Error", "Invalid inputs for Logistic Regression parameters.")
            return

        base_model = LogisticRegression(C=c_value, max_iter=max_iter, random_state=42)
        
        if y_train.ndim > 1 and y_train.shape[1] > 1:
            self.model_classification = MultiOutputClassifier(base_model)
        else:
            self.model_classification = base_model

        self.model_classification.fit(X_train_scaled, y_train)

        y_pred = self.model_classification.predict(X_test_scaled)
        self.display_classification_results(X_test_scaled, y_test, y_pred, "Logistic Regression")

    # --- NEW: KNN CLASSIFICATION ALGORITHM ---
    def knn_classification(self, X_train, X_test, y_train, y_test):

        self.scaler_classification = StandardScaler()
        X_train_scaled = self.scaler_classification.fit_transform(X_train)
        X_test_scaled = self.scaler_classification.transform(X_test)
        self.label_encoder = None

        try:
            n_neighbors = int(self.knn_n_neighbors_var_clf.get())
            weights = self.knn_weights_var_clf.get()
            p = int(self.knn_p_var_clf.get())
        except ValueError:
            messagebox.showerror("Error", "Invalid inputs for KNN parameters.")
            return

        base_model = KNeighborsClassifier(n_neighbors=n_neighbors, weights=weights, p=p)
        
        # KNeighborsClassifier theoretically supports multi-output out of the box, 
        # but using the MultiOutput wrapper here keeps the string-data parsing perfectly aligned with SVC/LDA.
        if y_train.ndim > 1 and y_train.shape[1] > 1:
            self.model_classification = MultiOutputClassifier(base_model)
        else:
            self.model_classification = base_model

        self.model_classification.fit(X_train_scaled, y_train)

        y_pred = self.model_classification.predict(X_test_scaled)
        self.display_classification_results(X_test_scaled, y_test, y_pred, "KNN")

###################################################### end of classification model functions ######################################################
        
#################################### EXPLORATIVE METHOD TAB #################################################

# ==========================================
    # 1. UI CREATION & DYNAMIC BUTTONS
    # ==========================================

