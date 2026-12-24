# ui/tabs/preprocessing_tab.py
# ═══════════════════════════════════════════════════════════════
# PreprocessingTabMixin: Preprocessing tab UI, pipeline builder,
# and all preprocessing math functions (SNV, MSC, SG, etc.)
# ═══════════════════════════════════════════════════════════════

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
import pandas as pd
from scipy.signal import savgol_filter
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

from core import processing as pr

# Preprocessing-tab names → recorded step ops (core/processing.py)
STEP_OPS = {
    "Mean Centering": "row_center", "Max Norm": "max_norm", "Area Norm": "area_norm",
    "Unit Vector": "unit_vector", "SNV": "snv", "MSC": "msc", "Savitzky-Golay": "savgol",
    "1D Derivative": "deriv1", "2D Derivative": "deriv2", "PCA": "pca",
}


class PreprocessingTabMixin:
    """Mixin providing create_preprocessing_tab(), pipeline builder, and preprocessing functions."""

    def create_preprocessing_tab(self):
        # Color Palette based on the uploaded image
        APP_BG = "#e6e6e6"          # Outer gray background
        PANEL_BG = "#f4f7f9"        # Slight off-white/blue for main panels
        HEADER_TEXT = "#004b87"     # Dark blue for headers
        BOX_BLUE = "#d9edf7"        # Light blue inner box

        # Main App Background
        main_frame = tk.Frame(self.tab_preprocessing, bg=APP_BG, padx=15, pady=15)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(0, weight=1, minsize=520)  # Controls
        main_frame.grid_columnconfigure(1, weight=3)  # Plot
        
        # ==========================================
        # CONTROLS FRAME (Left Side)
        # ==========================================
        controls_container = tk.Frame(main_frame, bg=PANEL_BG, padx=15, pady=15, highlightbackground="#cccccc", highlightthickness=1)
        controls_container.grid(row=0, column=0, sticky='nswe', padx=(0, 10))

        # ─────────────────────────────────────────
        # SECTION 1 ▸ SG / DERIVATIVE PARAMETERS
        # ─────────────────────────────────────────
        param_outer = tk.LabelFrame(controls_container, text=" SG / Derivative Parameters ",
                                     bg=PANEL_BG, fg=HEADER_TEXT, font=("Segoe UI", 10, "bold"),
                                     padx=10, pady=10)
        param_outer.pack(fill=tk.X, pady=(0, 10))

        param_inner = tk.Frame(param_outer, bg=BOX_BLUE, highlightbackground="#bce8f1",
                               highlightthickness=1, padx=8, pady=8)
        param_inner.pack(fill=tk.BOTH, expand=True)

        self.sg_window = tk.IntVar(value=7)
        self.sg_polyorder = tk.IntVar(value=2)

        # — Window Size row —
        ws_row = tk.Frame(param_inner, bg=BOX_BLUE)
        ws_row.pack(fill=tk.X, pady=5)
        tk.Label(ws_row, text="Window Size:", bg=BOX_BLUE, fg=HEADER_TEXT,
                 font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(5, 10))
        def _ws_dec():
            v = self.sg_window.get()
            if v - 2 >= 3: self.sg_window.set(v - 2)
        def _ws_inc():
            self.sg_window.set(self.sg_window.get() + 2)
        tk.Button(ws_row, text="\u2212", bg="#ffffff", fg=HEADER_TEXT, font=("Segoe UI", 10, "bold"),
                  relief="solid", bd=1, width=3, cursor="hand2", command=_ws_dec,
                  activebackground="#e8edf2").pack(side=tk.LEFT)
        tk.Entry(ws_row, textvariable=self.sg_window, width=6, justify="center",
                 bg="#ffffff", fg=HEADER_TEXT, font=("Segoe UI", 10, "bold"),
                 relief="flat", highlightbackground="#bce8f1", highlightthickness=1
                 ).pack(side=tk.LEFT, padx=3)
        tk.Button(ws_row, text="+", bg="#ffffff", fg=HEADER_TEXT, font=("Segoe UI", 10, "bold"),
                  relief="solid", bd=1, width=3, cursor="hand2", command=_ws_inc,
                  activebackground="#e8edf2").pack(side=tk.LEFT)

        # — Polyorder row —
        po_row = tk.Frame(param_inner, bg=BOX_BLUE)
        po_row.pack(fill=tk.X, pady=5)
        tk.Label(po_row, text="Polyorder:", bg=BOX_BLUE, fg=HEADER_TEXT,
                 font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(5, 25))
        def _po_dec():
            v = self.sg_polyorder.get()
            if v - 1 >= 1: self.sg_polyorder.set(v - 1)
        def _po_inc():
            self.sg_polyorder.set(self.sg_polyorder.get() + 1)
        tk.Button(po_row, text="\u2212", bg="#ffffff", fg=HEADER_TEXT, font=("Segoe UI", 10, "bold"),
                  relief="solid", bd=1, width=3, cursor="hand2", command=_po_dec,
                  activebackground="#e8edf2").pack(side=tk.LEFT)
        tk.Entry(po_row, textvariable=self.sg_polyorder, width=6, justify="center",
                 bg="#ffffff", fg=HEADER_TEXT, font=("Segoe UI", 10, "bold"),
                 relief="flat", highlightbackground="#bce8f1", highlightthickness=1
                 ).pack(side=tk.LEFT, padx=3)
        tk.Button(po_row, text="+", bg="#ffffff", fg=HEADER_TEXT, font=("Segoe UI", 10, "bold"),
                  relief="solid", bd=1, width=3, cursor="hand2", command=_po_inc,
                  activebackground="#e8edf2").pack(side=tk.LEFT)

        # — PCA Components row —
        if not hasattr(self, 'pca_comp_var'):
            self.pca_comp_var = tk.IntVar(value=5)

        pca_sep = tk.Frame(param_inner, bg="#bce8f1", height=1)
        pca_sep.pack(fill=tk.X, pady=6)
        pca_row = tk.Frame(param_inner, bg=BOX_BLUE)
        pca_row.pack(fill=tk.X, pady=5)
        tk.Label(pca_row, text="PCA Components:", bg=BOX_BLUE, fg=HEADER_TEXT,
                 font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(5, 10))
        def _pca_dec():
            v = self.pca_comp_var.get()
            if v - 1 >= 1: self.pca_comp_var.set(v - 1)
        def _pca_inc():
            self.pca_comp_var.set(self.pca_comp_var.get() + 1)
        tk.Button(pca_row, text="\u2212", bg="#ffffff", fg=HEADER_TEXT, font=("Segoe UI", 10, "bold"),
                  relief="solid", bd=1, width=3, cursor="hand2", command=_pca_dec,
                  activebackground="#e8edf2").pack(side=tk.LEFT)
        tk.Entry(pca_row, textvariable=self.pca_comp_var, width=6, justify="center",
                 bg="#ffffff", fg=HEADER_TEXT, font=("Segoe UI", 10, "bold"),
                 relief="flat", highlightbackground="#bce8f1", highlightthickness=1
                 ).pack(side=tk.LEFT, padx=3)
        tk.Button(pca_row, text="+", bg="#ffffff", fg=HEADER_TEXT, font=("Segoe UI", 10, "bold"),
                  relief="solid", bd=1, width=3, cursor="hand2", command=_pca_inc,
                  activebackground="#e8edf2").pack(side=tk.LEFT)

        # ─────────────────────────────────────────
        # SECTION 2 ▸ PREPROCESSING PIPELINE
        # ─────────────────────────────────────────
        pipe_hdr = tk.Frame(controls_container, bg=PANEL_BG)
        pipe_hdr.pack(fill=tk.X, pady=(10, 2))
        tk.Label(pipe_hdr, text="\u25bc", bg=PANEL_BG, fg=HEADER_TEXT,
                 font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT)
        tk.Label(pipe_hdr, text=" Preprocessing Pipeline", bg=PANEL_BG, fg=HEADER_TEXT,
                 font=("Segoe UI", 11, "bold")).pack(side=tk.LEFT)

        tk.Label(controls_container,
                 text="Click methods below to add steps. Click \u00d7 to remove.",
                 bg=PANEL_BG, fg="#6c7a89", font=("Segoe UI", 8)
                 ).pack(anchor="w", pady=(0, 5))

        pipe_steps_box = tk.Frame(controls_container, bg=PANEL_BG)
        pipe_steps_box.pack(fill=tk.X, pady=(0, 5))

        # Pipeline state
        pipe_list = []

        # Method → command mapping (for individual button clicks)
        method_cmds = {
            "Mean Centering": self.btn_mean_centering,
            "Max Norm": self.btn_max_norm,
            "Area Norm": self.btn_area_norm,
            "Unit Vector": self.btn_unit_vector,
            "SNV": self.snv_button_clicked,
            "MSC": self.msc_button_clicked,
            "Savitzky-Golay": self.sg_button_clicked,
            "1D Derivative": self.first_derivative_button_clicked,
            "2D Derivative": self.second_derivative_button_clicked,
        }

        def _rebuild_pipe():
            for w in pipe_steps_box.winfo_children():
                w.destroy()
            for idx, name in enumerate(pipe_list):
                if idx > 0:
                    tk.Label(pipe_steps_box, text="\u25bc", bg=PANEL_BG, fg=HEADER_TEXT,
                             font=("Segoe UI", 9)).pack(pady=1)
                card = tk.Frame(pipe_steps_box, bg="#ffffff",
                                highlightbackground="#c5cdd6", highlightthickness=1)
                card.pack(fill=tk.X, pady=2)
                inner = tk.Frame(card, bg="#ffffff", padx=8, pady=6)
                inner.pack(fill=tk.X)
                tk.Label(inner, text="\u22ee\u22ee", bg="#ffffff", fg="#c5cdd6",
                         font=("Segoe UI", 10)).pack(side=tk.LEFT, padx=(0, 6))
                tk.Label(inner, text=str(idx + 1), bg=HEADER_TEXT, fg="white",
                         font=("Segoe UI", 8, "bold"), width=3
                         ).pack(side=tk.LEFT, padx=(0, 8))
                tk.Label(inner, text=name, bg="#ffffff", fg="#2c3e50",
                         font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT, fill=tk.X, expand=True)
                x_lbl = tk.Label(inner, text="\u00d7", bg="#ffffff", fg="#95a5b6",
                                 font=("Segoe UI", 13), cursor="hand2")
                x_lbl.pack(side=tk.RIGHT, padx=(8, 0))
                _i = idx
                x_lbl.bind("<Button-1>", lambda e, ii=_i: _remove_pipe(ii))
                x_lbl.bind("<Enter>", lambda e, w=x_lbl: w.config(fg="#c0392b"))
                x_lbl.bind("<Leave>", lambda e, w=x_lbl: w.config(fg="#95a5b6"))

        def _add_pipe(name):
            pipe_list.append(name)
            _rebuild_pipe()

        def _remove_pipe(idx):
            if 0 <= idx < len(pipe_list):
                pipe_list.pop(idx)
                _rebuild_pipe()

        def _clear_pipe():
            pipe_list.clear()
            _rebuild_pipe()

        def _apply_pipe():
            """Execute pipeline steps sequentially: output of step N → input of step N+1.
               Only the final result is saved and plotted."""
            if not pipe_list:
                messagebox.showinfo("Info", "Pipeline is empty. Add steps first.")
                return
            if self.input_data is None:
                messagebox.showwarning("Warning", "No data loaded.")
                return

            # Each step is fitted on the current data and recorded, so a saved model can replay it.
            data = self.input_data.copy()
            pipeline_name = " + ".join(pipe_list)
            steps = []
            for step_idx, step_name in enumerate(pipe_list):
                op = STEP_OPS.get(step_name)
                if op is None:
                    messagebox.showerror("Error", f"Unknown step: {step_name}")
                    return
                try:
                    data, step = pr.fit_step(op, data, **self._step_params(op))
                except Exception as e:
                    messagebox.showerror("Error", f"Pipeline failed at step {step_idx + 1}: {step_name}\n\n{e}")
                    return
                steps.append(step)
            self._record_steps(steps)

            # Save final result
            ref_values = self.reference_values
            if len(ref_values) != data.shape[0]:
                ref_values = ref_values[:data.shape[0]]
            data_ref = np.column_stack([ref_values, data])
            self.save_data(data_ref, f"{pipeline_name} Data")

            # === AUTO-UPDATE: Store processed data for all downstream tabs ===
            self.input_data = data
            # Update wavelengths if column count changed (derivatives reduce columns)
            if hasattr(self, 'wavelengths') and self.wavelengths is not None:
                if len(self.wavelengths) != data.shape[1]:
                    self.wavelengths = self.wavelengths[:data.shape[1]]
            # Update reference_values if row count changed
            if len(self.reference_values) != data.shape[0]:
                self.reference_values = self.reference_values[:data.shape[0]]
            # Update data status
            self._update_data_status(pipeline_name)

            # Plot final result
            self.preprocess_plot_data(data=data, plot_source=pipeline_name)

        # Action row
        act_row = tk.Frame(controls_container, bg=PANEL_BG)
        act_row.pack(fill=tk.X, pady=(3, 8))
        tk.Button(act_row, text="\u25b6 Apply Pipeline", bg="#27ae60", fg="white",
                  font=("Segoe UI", 9, "bold"), relief="flat", bd=0,
                  padx=14, pady=4, cursor="hand2", command=_apply_pipe,
                  activebackground="#219a52", activeforeground="white"
                  ).pack(side=tk.LEFT, padx=(0, 8))
        tk.Button(act_row, text="\U0001f5d1 Clear", bg="#c0392b", fg="white",
                  font=("Segoe UI", 9, "bold"), relief="flat", bd=0,
                  padx=14, pady=4, cursor="hand2", command=_clear_pipe,
                  activebackground="#a93226", activeforeground="white"
                  ).pack(side=tk.LEFT)

        # ─────────────────────────────────────────
        # AVAILABLE METHODS
        # ─────────────────────────────────────────
        tk.Frame(controls_container, bg="#c5cdd6", height=1).pack(fill=tk.X, pady=8)
        tk.Label(controls_container, text="Available Methods", bg=PANEL_BG, fg="#6c7a89",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 5))

        # --- Normalization & Centering ---
        norm_lbl = tk.Label(controls_container, text="Normalization & Centering", bg=PANEL_BG,
                            fg=HEADER_TEXT, font=("Segoe UI", 9, "bold"))
        norm_lbl.pack(anchor="w", pady=(3, 2))
        norm_row = tk.Frame(controls_container, bg=PANEL_BG)
        norm_row.pack(fill=tk.X, pady=(0, 5))
        for name, clr in [("Mean Centering", "#337ab7"), ("Max Norm", "#337ab7"),
                           ("Area Norm", "#337ab7"), ("Unit Vector", "#337ab7"),
                           ("SNV", "#337ab7"), ("MSC", "#337ab7")]:
            b = tk.Button(norm_row, text="\u229e " + name, bg=clr, fg="white",
                      font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
                      padx=8, pady=3, cursor="hand2",
                      activebackground="#286090", activeforeground="white",
                      command=lambda n=name: _add_pipe(n))
            b.pack(side=tk.LEFT, padx=2, pady=2)

        # --- Smoothing & Derivatives ---
        sm_lbl = tk.Label(controls_container, text="Smoothing & Derivatives", bg=PANEL_BG,
                          fg=HEADER_TEXT, font=("Segoe UI", 9, "bold"))
        sm_lbl.pack(anchor="w", pady=(3, 2))
        sm_row = tk.Frame(controls_container, bg=PANEL_BG)
        sm_row.pack(fill=tk.X, pady=(0, 5))
        for name, clr in [("Savitzky-Golay", "#27ae60"), ("1D Derivative", "#e67e22"),
                           ("2D Derivative", "#c0392b")]:
            b = tk.Button(sm_row, text="\u229e " + name, bg=clr, fg="white",
                      font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
                      padx=8, pady=3, cursor="hand2",
                      activebackground="#2c3e50", activeforeground="white",
                      command=lambda n=name: _add_pipe(n))
            b.pack(side=tk.LEFT, padx=2, pady=2)

        # --- Dimensionality Reduction ---
        dr_lbl = tk.Label(controls_container, text="Dimensionality Reduction", bg=PANEL_BG,
                          fg=HEADER_TEXT, font=("Segoe UI", 9, "bold"))
        dr_lbl.pack(anchor="w", pady=(3, 2))
        dr_row = tk.Frame(controls_container, bg=PANEL_BG)
        dr_row.pack(fill=tk.X, pady=(0, 5))
        b = tk.Button(dr_row, text="\u229e PCA", bg="#0097a7", fg="white",
                  font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
                  padx=8, pady=3, cursor="hand2",
                  activebackground="#00838f", activeforeground="white",
                  command=lambda: _add_pipe("PCA"))
        b.pack(side=tk.LEFT, padx=2, pady=2)

        # ==========================================
        # PLOTTING FRAME (Right Side)
        # ==========================================
        plot_frame = tk.Frame(main_frame, bg="white", padx=5, pady=5, highlightbackground="#cccccc", highlightthickness=1)
        plot_frame.grid(row=0, column=1, sticky='nswe')
        
        self.plot_canvas_preprocessing = tk.Frame(plot_frame, bg="white")
        self.plot_canvas_preprocessing.pack(fill=tk.BOTH, expand=True)
        
        self.fig_preprocessing, self.ax_preprocessing = plt.subplots(figsize=(10, 10))
        
        PLOT_TEXT_COLOR = "#333333"
        self.ax_preprocessing.set_xlabel('Wavelength (nm)', color=PLOT_TEXT_COLOR)
        self.ax_preprocessing.set_ylabel('Absorbance', color=PLOT_TEXT_COLOR)
        self.ax_preprocessing.spines['bottom'].set_color(PLOT_TEXT_COLOR)
        self.ax_preprocessing.spines['left'].set_color(PLOT_TEXT_COLOR)
        self.ax_preprocessing.tick_params(colors=PLOT_TEXT_COLOR)
        
        # Adding Navigation Toolbar
        self.toolbar_frame_preprocessing = tk.Frame(self.plot_canvas_preprocessing, bg="white")
        self.toolbar_frame_preprocessing.pack(fill=tk.X, side=tk.TOP, padx=5, pady=5)
        
        self.canvas_preprocessing = FigureCanvasTkAgg(self.fig_preprocessing, master=self.plot_canvas_preprocessing)
        self.canvas_preprocessing.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
        self.toolbar_preprocessing = NavigationToolbar2Tk(self.canvas_preprocessing, self.toolbar_frame_preprocessing)
        self.toolbar_preprocessing.update()

    # ==========================================
    # MATH LOGIC (Core Operations)
    # ==========================================
    def mean_centering(self, X):
        mean = X.mean(axis=1, keepdims=True)
        return X - mean

    def unit_vector_normalization(self, X):
        norm = np.linalg.norm(X, axis=1, keepdims=True)
        norm[norm == 0] = 1
        return X / norm

    def area_normalization(self, X):
        row_sums = X.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1
        return X / row_sums

    def maximum_normalization(self, X):
        row_maxima = X.max(axis=1, keepdims=True)
        row_maxima[row_maxima == 0] = 1
        return X / row_maxima

    def _step_params(self, op):
        """Current settings for steps that have parameters."""
        if op == "savgol":
            return {"window": int(self.sg_window.get()), "poly": int(self.sg_polyorder.get())}
        if op == "pca":
            try:
                return {"n_components": int(self.pca_comp_var.get())}
            except Exception:
                return {"n_components": 5}
        return {}

    def _record_steps(self, steps):
        """Append applied steps to the processing recipe; None marks the recipe as not replayable."""
        recipe = getattr(self, "recipe", None)
        if recipe is None:
            return
        if steps is None:
            recipe["complete"] = False
            recipe["notes"].append("A preprocessing step was applied that could not be recorded.")
        else:
            recipe["steps"].extend(steps)

    def snv(self, input_data):
        try:
            mean = input_data.mean(axis=1, keepdims=True)
            std = input_data.std(axis=1, keepdims=True)        
            snv_data = (input_data - mean) / std
            return snv_data
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")
            return None

    def msc(self, input_data, reference=None):
        try:
            data_msc = np.zeros_like(input_data)
            input_copy = input_data.copy()
            for i in range(input_copy.shape[0]):
                input_copy[i, :] -= input_copy[i, :].mean()
                
            if reference is None:    
                ref = np.mean(input_copy, axis=0)
            else:
                ref = reference
                
            for i in range(input_copy.shape[0]):
                fit = np.polyfit(ref, input_copy[i, :], 1, full=True)
                data_msc[i, :] = (input_copy[i, :] - fit[0][1]) / fit[0][0]
            return data_msc, ref
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")
            return None, None

    def sg_filter(self, input_data):
        window_length = self.sg_window.get()
        polyorder = self.sg_polyorder.get()

        if window_length % 2 == 0:
            messagebox.showerror("Error", "Window length must be an odd number.")
            return None
        if polyorder >= window_length:
            messagebox.showerror("Error", "Polyorder must be less than window length.")
            return None
        if window_length > input_data.shape[1]:
            messagebox.showerror("Error", f"Window length cannot exceed wavelengths ({input_data.shape[1]}).")
            return None

        try:
            return savgol_filter(input_data, window_length=window_length, polyorder=polyorder, axis=1)
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred while applying the SG filter: {str(e)}")
            return None

    def first_derivative(self, input_data):
        try:
            return np.diff(input_data, axis=1)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to compute 1st derivative: {e}")
            return None

    def second_derivative(self, input_data):
        try:
            deriv1 = np.diff(input_data, axis=1)
            return np.diff(deriv1, axis=1)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to compute 2nd derivative: {e}")
            return None

    def _apply_pca_preprocess(self, input_data):
        """Apply PCA as a preprocessing step using the PCA components setting."""
        try:
            # Use the pca_comp_var from the Preprocess tab (shared with Model tab)
            n_comp = 5  # default
            if hasattr(self, 'pca_comp_var'):
                try:
                    n_comp = int(self.pca_comp_var.get())
                except:
                    pass
            max_comp = min(input_data.shape[0], input_data.shape[1])
            if n_comp > max_comp:
                n_comp = max_comp
            pca = PCA(n_components=n_comp)
            return pca.fit_transform(input_data)
        except Exception as e:
            messagebox.showerror("Error", f"PCA preprocessing failed: {e}")
            return input_data

    # Normalizations
    def btn_mean_centering(self):
        self.process_and_plot(self.mean_centering, "Mean Centering", "Mean Centered Data", op="row_center")

    def btn_max_norm(self):
        self.process_and_plot(self.maximum_normalization, "Maximum Normalization", "Max Norm Data", op="max_norm")

    def btn_area_norm(self):
        self.process_and_plot(self.area_normalization, "Area Normalization", "Area Norm Data", op="area_norm")

    def btn_unit_vector(self):
        self.process_and_plot(self.unit_vector_normalization, "Unit Vector Normalization", "Unit Vector Data", op="unit_vector")

    def snv_button_clicked(self):
        self.process_and_plot(self.snv, "SNV", "SNV Data", op="snv")

    def sg_button_clicked(self):
        self.process_and_plot(self.sg_filter, "Savitzky-Golay", "SG Data", op="savgol")

    def msc_button_clicked(self):
        if self.input_data is None:
            messagebox.showwarning("Warning", "No data loaded.")
            return
        try:
            msc_data, step = pr.fit_step("msc", self.input_data)
        except Exception as e:
            messagebox.showerror("Error", f"MSC failed: {e}")
            return
        if msc_data is not None:
            self._record_steps([step])
            data_ref = np.column_stack([self.reference_values, msc_data])
            self.save_data(data_ref, "MSC Data")
            # === AUTO-UPDATE: Store processed data for all downstream tabs ===
            self.input_data = msc_data
            self._update_data_status("MSC")
            self.preprocess_plot_data(data=msc_data, plot_source="MSC")

    def first_derivative_button_clicked(self):
        self.process_and_plot(self.first_derivative, "1st Derivative", "1st Deriv Data", op="deriv1")

    def second_derivative_button_clicked(self):
        self.process_and_plot(self.second_derivative, "2nd Derivative", "2nd Deriv Data", op="deriv2")

    def all_preprocess(self):
        if self.input_data is None or self.wavelengths is None:
            messagebox.showwarning("Warning", "No data or wavelengths loaded.")
            return

        try:
            fig, axes = plt.subplots(2, 3, figsize=(15, 10), num="All Preprocess")

            axes[0, 0].plot(self.wavelengths, self.input_data.T)
            axes[0, 0].set_title('Raw')
            
            snv_data = self.snv(self.input_data)
            if snv_data is not None:
                axes[0, 1].plot(self.wavelengths, snv_data.T)
            axes[0, 1].set_title('SNV')

            msc_data, _ = self.msc(self.input_data)
            if msc_data is not None:
                axes[0, 2].plot(self.wavelengths, msc_data.T)
            axes[0, 2].set_title('MSC')

            sg_data = self.sg_filter(self.input_data)
            if sg_data is not None:
                axes[1, 0].plot(self.wavelengths, sg_data.T)
            axes[1, 0].set_title('SG')

            if snv_data is not None:
                snv_sg_data = self.sg_filter(snv_data)
                if snv_sg_data is not None:
                    axes[1, 1].plot(self.wavelengths, snv_sg_data.T)
            axes[1, 1].set_title('SNV + SG')

            for ax in axes.flat:
                ax.set_xlabel('Wavelength (nm)')
                ax.set_ylabel('Absorbance')

            axes[1, 2].axis('off')
            fig.tight_layout()
            fig.show()
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred during processing: {str(e)}")

# ==========================================
    # BUTTON CALLBACKS
    # ==========================================
    def process_and_plot(self, process_func, title, save_name, op=None):
        """Apply one preprocessing step to the working data, record it, update the plot."""
        if self.input_data is None:
            messagebox.showwarning("Warning", "No data loaded.")
            return
        
        try:
            if op is not None:
                try:
                    processed_data, step = pr.fit_step(op, self.input_data, **self._step_params(op))
                except ValueError as e:
                    messagebox.showerror("Error", str(e))
                    return
            else:
                processed_data, step = process_func(self.input_data), None
            if processed_data is not None:
                self._record_steps([step] if step else None)
                # Account for size reductions in derivatives
                ref_len = processed_data.shape[1]
                ref_values = self.reference_values
                if len(ref_values) != processed_data.shape[0]:
                     ref_values = ref_values[:processed_data.shape[0]]

                data_ref = np.column_stack([ref_values, processed_data])
                self.save_data(data_ref, save_name)
                
                # --- FIX: Match wavelengths to new data shape ---
                if hasattr(self, 'wavelengths') and len(self.wavelengths) > 0:
                    matched_wavelengths = self.wavelengths[:processed_data.shape[1]]
                else:
                    matched_wavelengths = np.arange(processed_data.shape[1])

                # === AUTO-UPDATE: Store processed data for all downstream tabs ===
                self.input_data = processed_data
                # Update wavelengths if column count changed (derivatives reduce columns)
                if hasattr(self, 'wavelengths') and self.wavelengths is not None:
                    if len(self.wavelengths) != processed_data.shape[1]:
                        self.wavelengths = self.wavelengths[:processed_data.shape[1]]
                # Update reference_values if row count changed
                if len(self.reference_values) != processed_data.shape[0]:
                    self.reference_values = self.reference_values[:processed_data.shape[0]]
                # Update data status
                self._update_data_status(title)

                # Send matched_wavelengths to the plotting function
                self.preprocess_plot_data(data=processed_data, plot_source=title, wavelengths=matched_wavelengths)
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

    # ... (Keep your normalization/derivative button functions exactly as they are) ...

# ==========================================
    # PLOTTING LOGIC
    # ==========================================
    # FIX: Added 'wavelengths' parameter here
    def preprocess_plot_data(self, data=None, label=None, plot_source=None, legend_limit=10, target_ax=None, wavelengths=None):
        self.ax_preprocessing.clear() 
        
        input_data = np.array(data if data is not None else self.input_data)
        reference_values = self.reference_values
        
        # FIX: Safely determine the X-axis wavelengths
        if wavelengths is not None:
            current_wavelengths = wavelengths
        elif hasattr(self, 'wavelengths') and len(self.wavelengths) > 0:
            current_wavelengths = self.wavelengths[:input_data.shape[1]]
        else:
            current_wavelengths = np.arange(input_data.shape[1])

        self.plotted_lines = [] 
        
        # --- FIX 1: Safely find unique rows and clean up np.float64 types ---
        unique_refs = []
        for ref in reference_values:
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
            
        color_dict = dict(zip(unique_refs, colors))
        seen_labels = set()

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
            
            # Ensure row length matches wavelength length to prevent plot crashes
            safe_row = row[:len(current_wavelengths)]
            
            # Prevent duplicate legend entries
            if plot_label not in seen_labels:
                line, = self.ax_preprocessing.plot(current_wavelengths, safe_row, label=plot_label, color=assigned_color)
                seen_labels.add(plot_label)
            else:
                line, = self.ax_preprocessing.plot(current_wavelengths, safe_row, color=assigned_color)
                
            self.plotted_lines.append((line, plot_label))

        self.ax_preprocessing.set_xlabel('Wavelength (nm)', color='black', fontweight='bold')
        self.ax_preprocessing.set_ylabel('Absorbance', color='black', fontweight='bold')

        if plot_source:
            self.ax_preprocessing.set_title(f"Absorbance vs Wavelength ({plot_source})", color='black', fontweight='bold')
        else:
            self.ax_preprocessing.set_title("Absorbance vs Wavelength (RAW)", color='black', fontweight='bold')

        # Dynamic Legend
        def update_legend(start_idx=0):
            handles, labels = self.ax_preprocessing.get_legend_handles_labels()
            end_idx = min(start_idx + legend_limit, len(handles))
            
            if handles:
                # FIX: Moved legend outside the plot
                legend = self.ax_preprocessing.legend(
                    handles[start_idx:end_idx], labels[start_idx:end_idx], 
                    loc='upper left', bbox_to_anchor=(1.02, 1), ncol=1
                )
                legend.set_draggable(True)
                for legend_handle in legend.legend_handles:
                    legend_handle.set_linewidth(2.0)
                    
            # FIX: Squeeze plot to make room for external legend
            self.fig_preprocessing.subplots_adjust(right=0.8)
            self.canvas_preprocessing.draw()

        update_legend()

        def on_scroll(event):
            handles, _ = self.ax_preprocessing.get_legend_handles_labels()
            total_items = len(handles)
            
            if event.button == 'up':
                self.legend_start_idx = max(self.legend_start_idx - legend_limit, 0)
            elif event.button == 'down':
                self.legend_start_idx = min(self.legend_start_idx + legend_limit, max(0, total_items - legend_limit))
            update_legend(self.legend_start_idx)

        self.legend_start_idx = 0 
        self.canvas_preprocessing.mpl_connect('scroll_event', on_scroll)

        # Safely limit axis
        if len(self.plotted_lines) > 0 and len(current_wavelengths) > 0:
            self.ax_preprocessing.set_xlim([current_wavelengths[0], current_wavelengths[-1]])
            self.ax_preprocessing.set_ylim([input_data.min(), input_data.max()])
            
        self.ax_preprocessing.grid(True, linestyle='--', alpha=0.7)

        self.annotations = [] 
        def on_click(event):
            if event.button == 3: 
                min_distance = float('inf')
                closest_line = None
                closest_label = None

                for line, label in self.plotted_lines:
                    x_data, y_data = line.get_xdata(), line.get_ydata()
                    distances = [(x - event.xdata) ** 2 + (y - event.ydata) ** 2 for x, y in zip(x_data, y_data)]
                    if distances: 
                        min_dist = min(distances)
                        if min_dist < min_distance:
                            min_distance = min_dist
                            closest_line = line
                            closest_label = label

                if closest_line:
                    for annotation in self.annotations:
                        annotation.remove()
                    self.annotations.clear()

                    annotation = self.ax_preprocessing.annotate(
                        closest_label, 
                        xy=(event.xdata, event.ydata), 
                        xytext=(event.xdata + 10, event.ydata + 0.02),
                        arrowprops=dict(arrowstyle="->", color='red'),
                        fontsize=10, color='red', backgroundcolor='white'
                    )
                    self.annotations.append(annotation)
                    self.canvas_preprocessing.draw()

        self.canvas_preprocessing.mpl_connect('button_press_event', on_click)
        self.canvas_preprocessing.draw()

            #################################### END OF PREPROCESS TAB #################################################

    # ═══════════════════════════════════════════════════════════════════════
    # SHARED: Modern Dark-Themed Pipeline Builder UI
    # ═══════════════════════════════════════════════════════════════════════
    def _build_preprocessing_pipeline_section(self, parent, prefix):
        """
        Builds a modern dark-themed preprocessing pipeline UI with:
        1. Pipeline Builder - click to add/remove preprocessing steps
        2. Preprocessing Settings - dynamic parameter inputs per method
        3. Wavelength Partitions - card-based wavelength range selection
        
        Args:
            parent: Parent tkinter widget
            prefix: 'model' or 'clf' to differentiate variable names
        """
        # ═══════════════════════════════════════
        # THEME PALETTE (matches app windows)
        # ═══════════════════════════════════════
        BG      = "#f4f6f9"
        CARD    = "#ffffff"
        CARD_H  = "#e8edf2"
        BORDER  = "#c5cdd6"
        ACCENT  = "#004b87"
        WHITE   = "#2c3e50"
        GRAY    = "#6c7a89"
        DIM     = "#95a5b6"
        RED     = "#c0392b"
        SECTION_BG = "#e4e9ef"

        # ═══════════════════════════════════════
        # VARIABLE NAME MAPPING (backward compat)
        # ═══════════════════════════════════════
        if prefix == 'model':
            vn = dict(method='preprocess_method', position='preprocess_position',
                      sg_poly='sg_polyorder', sg_win='sg_window',
                      pca='pca_comp_var', count='wave_selection_count',
                      start='start_column_selection', end='end_column_selection')
        else:
            vn = dict(method='prep_method_clf', position='prep_pos_clf',
                      sg_poly='sg_polyorder_clf', sg_win='sg_window_clf',
                      pca='pca_comp_var_clf', count='clf_wave_selection_count',
                      start='clf_start_column_selection', end='clf_end_column_selection')

        # Create backward-compatible tk variables (reuse if already exist)
        if not hasattr(self, vn['method']):
            setattr(self, vn['method'],   tk.StringVar(value="None"))
        else:
            getattr(self, vn['method']).set("None")
        if not hasattr(self, vn['position']):
            setattr(self, vn['position'], tk.StringVar(value="None"))
        else:
            getattr(self, vn['position']).set("None")
        if not hasattr(self, vn['sg_poly']):
            setattr(self, vn['sg_poly'],  tk.IntVar(value=2))
        if not hasattr(self, vn['sg_win']):
            setattr(self, vn['sg_win'],   tk.IntVar(value=7))
        if not hasattr(self, vn['pca']):
            setattr(self, vn['pca'],      tk.IntVar(value=5))
        setattr(self, vn['count'],    0)

        # Mutable state for closures
        pipeline   = []   # list of method-name strings
        partitions = []   # list of (start_var, end_var, card_widget)
        sel_part   = [0]  # selected partition index

        # ═══════════════════════════════════════
        # SYNC: pipeline list → StringVar
        # ═══════════════════════════════════════
        def sync_method_var():
            if not pipeline:
                getattr(self, vn['method']).set("None")
            else:
                getattr(self, vn['method']).set(" + ".join(pipeline))
            _rebuild_settings()
            if pipeline:
                rb_before.config(state="normal")
                rb_after.config(state="normal")
            else:
                getattr(self, vn['position']).set("None")
                rb_before.config(state="disabled")
                rb_after.config(state="disabled")

        # ═══════════════════════════════════════
        # MAIN DARK CONTAINER
        # ═══════════════════════════════════════
        root_frame = tk.Frame(parent, bg=BG)
        root_frame.pack(fill=tk.BOTH, expand=True)

        # ───────────────────────────────────────
        # SECTION 1 ▸ PREPROCESSING PIPELINE
        # ───────────────────────────────────────
        hdr = tk.Frame(root_frame, bg=BG)
        hdr.pack(fill=tk.X, padx=15, pady=(15, 2))
        tk.Label(hdr, text="▼", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 14, "bold")).pack(side=tk.LEFT)
        tk.Label(hdr, text=" Preprocessing Pipeline", bg=BG, fg=WHITE,
                 font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT)

        tk.Label(root_frame,
                 text="Click methods below to add steps, or drag steps to reorder.",
                 bg=BG, fg=GRAY, font=("Segoe UI", 9)
                 ).pack(anchor="w", padx=15, pady=(0, 8))

        steps_box = tk.Frame(root_frame, bg=BG)
        steps_box.pack(fill=tk.X, padx=15, pady=(0, 5))

        # ── rebuild step cards ──
        def _rebuild_steps():
            for w in steps_box.winfo_children():
                w.destroy()
            for idx, name in enumerate(pipeline):
                if idx > 0:
                    tk.Label(steps_box, text="▼", bg=BG, fg=ACCENT,
                             font=("Segoe UI", 10)).pack(pady=1)
                card = tk.Frame(steps_box, bg=CARD,
                                highlightbackground=BORDER, highlightthickness=1)
                card.pack(fill=tk.X, pady=2)
                inner = tk.Frame(card, bg=CARD, padx=10, pady=8)
                inner.pack(fill=tk.X)
                # drag handle
                tk.Label(inner, text="⋮⋮", bg=CARD, fg=DIM,
                         font=("Segoe UI", 12)).pack(side=tk.LEFT, padx=(0, 8))
                # number badge
                tk.Label(inner, text=str(idx + 1), bg=ACCENT, fg=WHITE,
                         font=("Segoe UI", 9, "bold"), width=3
                         ).pack(side=tk.LEFT, padx=(0, 10))
                # method label
                tk.Label(inner, text=name, bg=CARD, fg=WHITE,
                         font=("Segoe UI", 11, "bold")).pack(side=tk.LEFT, fill=tk.X, expand=True)
                # × close
                x_lbl = tk.Label(inner, text="×", bg=CARD, fg=GRAY,
                                 font=("Segoe UI", 14), cursor="hand2")
                x_lbl.pack(side=tk.RIGHT, padx=(10, 0))
                _i = idx
                x_lbl.bind("<Button-1>", lambda e, ii=_i: _remove_step(ii))
                x_lbl.bind("<Enter>", lambda e, w=x_lbl: w.config(fg=RED))
                x_lbl.bind("<Leave>", lambda e, w=x_lbl: w.config(fg=GRAY))
            sync_method_var()

        def _add_step(name):
            pipeline.append(name)
            _rebuild_steps()

        def _remove_step(idx):
            if 0 <= idx < len(pipeline):
                pipeline.pop(idx)
                _rebuild_steps()

        def _clear_pipeline():
            pipeline.clear()
            _rebuild_steps()

        # action row
        act = tk.Frame(root_frame, bg=BG)
        act.pack(fill=tk.X, padx=15, pady=(3, 8))
        tk.Button(act, text="+ Add Step", bg=CARD, fg=ACCENT,
                  font=("Segoe UI", 9, "bold"), relief="solid", bd=1,
                  padx=12, pady=4, cursor="hand2",
                  activebackground=ACCENT, activeforeground="#ffffff"
                  ).pack(side=tk.LEFT, padx=(0, 10))
        tk.Button(act, text="\U0001f5d1 Clear", bg=RED, fg="#ffffff",
                  font=("Segoe UI", 9, "bold"), relief="flat", bd=0,
                  padx=15, pady=4, cursor="hand2",
                  activebackground="#a93226", activeforeground="#ffffff",
                  command=_clear_pipeline).pack(side=tk.LEFT)

        # ── available methods ──
        tk.Label(root_frame, text="Available Methods", bg=BG, fg=GRAY,
                 font=("Segoe UI", 10)).pack(anchor="w", padx=15, pady=(3, 4))

        avail = [
            ("None",            "#95a5b6", "#f4f6f9"),
            ("SNV",             "#ffffff", "#337ab7"),
            ("MSC",             "#ffffff", "#337ab7"),
            ("Savitzky-Golay",  "#ffffff", "#27ae60"),
            ("1D Derivative",   "#ffffff", "#e67e22"),
            ("2D Derivative",   "#ffffff", "#c0392b"),
            ("Mean Centering",  "#ffffff", "#7f8c8d"),
            ("Max Norm",        "#ffffff", "#7f8c8d"),
            ("Area Norm",       "#ffffff", "#7f8c8d"),
            ("Unit Vector",     "#ffffff", "#7f8c8d"),
            ("PCA",             "#ffffff", "#0097a7"),
        ]
        tag_frame = tk.Frame(root_frame, bg=BG)
        tag_frame.pack(fill=tk.X, padx=15, pady=(0, 8))
        row_fr = None
        for ti, (tname, tfg, tbg) in enumerate(avail):
            if ti % 6 == 0:
                row_fr = tk.Frame(tag_frame, bg=BG)
                row_fr.pack(fill=tk.X, pady=2)
            lbl = "\u229e " + tname if tname != "None" else tname
            cmd = (lambda n=tname: _add_step(n)) if tname != "None" else _clear_pipeline
            btn = tk.Button(row_fr, text=lbl, bg=tbg, fg=tfg,
                      font=("Segoe UI", 9, "bold"), relief="flat", bd=0,
                      padx=10, pady=4, cursor="hand2",
                      activebackground=CARD_H, activeforeground=WHITE,
                      command=cmd)
            btn.pack(side=tk.LEFT, padx=3)
            _tbg = tbg
            btn.bind("<Enter>", lambda e, w=btn, c=_tbg: w.config(bg="#2c3e50", fg="#ffffff"))
            btn.bind("<Leave>", lambda e, w=btn, bg_c=_tbg, fg_c=tfg: w.config(bg=bg_c, fg=fg_c))

        # divider
        tk.Frame(root_frame, bg=BORDER, height=1).pack(fill=tk.X, padx=15, pady=10)

        # ───────────────────────────────────────
        # SECTION 2 ▸ PREPROCESSING SETTINGS
        # ───────────────────────────────────────
        sh = tk.Frame(root_frame, bg=SECTION_BG, highlightbackground=BORDER, highlightthickness=1)
        sh.pack(fill=tk.X, padx=15)
        tk.Label(sh, text="Preprocessing Settings", bg=SECTION_BG, fg=WHITE,
                 font=("Segoe UI", 11, "bold"), padx=10, pady=6).pack(anchor="w")

        settings_box = tk.Frame(root_frame, bg=BG)
        settings_box.pack(fill=tk.X, padx=15, pady=(5, 8))

        def _rebuild_settings():
            for w in settings_box.winfo_children():
                w.destroy()

            # ── SG / Derivative Parameters (always visible, matches Preprocess tab) ──
            tk.Label(settings_box, text="SG / Derivative Parameters:", bg=BG, fg=WHITE,
                     font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(5, 4))

            sg_win_var = getattr(self, vn['sg_win'])
            sg_poly_var = getattr(self, vn['sg_poly'])

            # — Window Size row —
            ws_row = tk.Frame(settings_box, bg=BG)
            ws_row.pack(fill=tk.X, pady=3)
            tk.Label(ws_row, text="Window Size:", bg=BG, fg=GRAY,
                     font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(5, 10))
            def _ws_dec():
                v = sg_win_var.get()
                if v - 2 >= 3: sg_win_var.set(v - 2)
            def _ws_inc():
                sg_win_var.set(sg_win_var.get() + 2)
            tk.Button(ws_row, text="\u2212", bg=CARD, fg=GRAY,
                      font=("Segoe UI", 10, "bold"), relief="flat",
                      width=3, cursor="hand2", command=_ws_dec,
                      activebackground=CARD_H).pack(side=tk.LEFT)
            tk.Entry(ws_row, textvariable=sg_win_var, width=6, justify="center",
                     bg=CARD, fg=WHITE, font=("Segoe UI", 10),
                     insertbackground=WHITE, relief="flat", bd=0,
                     highlightbackground=BORDER, highlightthickness=1
                     ).pack(side=tk.LEFT, padx=3)
            tk.Button(ws_row, text="+", bg=CARD, fg=GRAY,
                      font=("Segoe UI", 10, "bold"), relief="flat",
                      width=3, cursor="hand2", command=_ws_inc,
                      activebackground=CARD_H).pack(side=tk.LEFT)

            # — Polyorder row —
            po_row = tk.Frame(settings_box, bg=BG)
            po_row.pack(fill=tk.X, pady=3)
            tk.Label(po_row, text="Polyorder:", bg=BG, fg=GRAY,
                     font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(5, 25))
            def _po_dec():
                v = sg_poly_var.get()
                if v - 1 >= 1: sg_poly_var.set(v - 1)
            def _po_inc():
                sg_poly_var.set(sg_poly_var.get() + 1)
            tk.Button(po_row, text="\u2212", bg=CARD, fg=GRAY,
                      font=("Segoe UI", 10, "bold"), relief="flat",
                      width=3, cursor="hand2", command=_po_dec,
                      activebackground=CARD_H).pack(side=tk.LEFT)
            tk.Entry(po_row, textvariable=sg_poly_var, width=6, justify="center",
                     bg=CARD, fg=WHITE, font=("Segoe UI", 10),
                     insertbackground=WHITE, relief="flat", bd=0,
                     highlightbackground=BORDER, highlightthickness=1
                     ).pack(side=tk.LEFT, padx=3)
            tk.Button(po_row, text="+", bg=CARD, fg=GRAY,
                      font=("Segoe UI", 10, "bold"), relief="flat",
                      width=3, cursor="hand2", command=_po_inc,
                      activebackground=CARD_H).pack(side=tk.LEFT)

            # ── PCA Components ──
            tk.Frame(settings_box, bg=BORDER, height=1).pack(fill=tk.X, pady=8)
            tk.Label(settings_box, text="PCA Components:", bg=BG, fg=WHITE,
                     font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(5, 4))

            pca_var = getattr(self, vn['pca'])
            pca_row = tk.Frame(settings_box, bg=BG)
            pca_row.pack(fill=tk.X, pady=3)
            tk.Label(pca_row, text="N Components:", bg=BG, fg=GRAY,
                     font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(5, 10))
            def _pca_dec():
                v = pca_var.get()
                if v - 1 >= 1: pca_var.set(v - 1)
            def _pca_inc():
                pca_var.set(pca_var.get() + 1)
            tk.Button(pca_row, text="\u2212", bg=CARD, fg=GRAY,
                      font=("Segoe UI", 10, "bold"), relief="flat",
                      width=3, cursor="hand2", command=_pca_dec,
                      activebackground=CARD_H).pack(side=tk.LEFT)
            tk.Entry(pca_row, textvariable=pca_var, width=6, justify="center",
                     bg=CARD, fg=WHITE, font=("Segoe UI", 10),
                     insertbackground=WHITE, relief="flat", bd=0,
                     highlightbackground=BORDER, highlightthickness=1
                     ).pack(side=tk.LEFT, padx=3)
            tk.Button(pca_row, text="+", bg=CARD, fg=GRAY,
                      font=("Segoe UI", 10, "bold"), relief="flat",
                      width=3, cursor="hand2", command=_pca_inc,
                      activebackground=CARD_H).pack(side=tk.LEFT)

        _rebuild_settings()

        # divider
        tk.Frame(root_frame, bg=BORDER, height=1).pack(fill=tk.X, padx=15, pady=10)

        # ── preprocess position ──
        pos_fr = tk.Frame(root_frame, bg=BG)
        pos_fr.pack(fill=tk.X, padx=15, pady=(0, 5))
        tk.Label(pos_fr, text="\u2699\ufe0f Preprocess Position", bg=BG, fg=WHITE,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 5))
        pos_var = getattr(self, vn['position'])
        rb_before = tk.Radiobutton(pos_fr, text="Before WL Selection",
                                   variable=pos_var, value="before",
                                   bg=BG, fg=GRAY, selectcolor=CARD,
                                   font=("Segoe UI", 9), state="disabled",
                                   activebackground=BG, activeforeground=WHITE)
        rb_before.pack(anchor="w", pady=1)
        rb_after = tk.Radiobutton(pos_fr, text="After WL Selection",
                                  variable=pos_var, value="after",
                                  bg=BG, fg=GRAY, selectcolor=CARD,
                                  font=("Segoe UI", 9), state="disabled",
                                  activebackground=BG, activeforeground=WHITE)
        rb_after.pack(anchor="w", pady=1)

        # store widget refs for state toggle
        if prefix == 'model':
            self.rb_before = rb_before
            self.rb_after  = rb_after
        else:
            self.rb_before_clf = rb_before
            self.rb_after_clf  = rb_after

        # divider
        tk.Frame(root_frame, bg=BORDER, height=1).pack(fill=tk.X, padx=15, pady=10)

        # ───────────────────────────────────────
        # SECTION 3 ▸ WAVELENGTH PARTITIONS
        # ───────────────────────────────────────
        wh = tk.Frame(root_frame, bg=BG)
        wh.pack(fill=tk.X, padx=15, pady=(0, 6))
        tk.Label(wh, text="\u2728 Wavelength Partitions", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT)

        parts_box = tk.Frame(root_frame, bg=BG)
        parts_box.pack(fill=tk.X, padx=15, pady=(0, 5))

        def _sync_wave_vars():
            setattr(self, vn['count'], len(partitions))
            for pi, (sv, ev, _) in enumerate(partitions):
                setattr(self, f"{vn['start']}{pi+1}", sv)
                setattr(self, f"{vn['end']}{pi+1}",   ev)

        def _make_wl_ctrl(par, label_text, var):
            """Start/End wavelength column with −/value/+."""
            col = tk.Frame(par, bg=CARD)
            col.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=5)
            tk.Label(col, text=label_text, bg=CARD, fg=GRAY,
                     font=("Segoe UI", 8)).pack(anchor="w")
            c = tk.Frame(col, bg=CARD); c.pack(anchor="w")
            def dec():
                v = var.get()
                if v - 10 >= 0: var.set(v - 10)
            def inc():
                var.set(var.get() + 10)
            tk.Button(c, text="\u2212", bg=CARD, fg=ACCENT, relief="solid", bd=1,
                      font=("Segoe UI", 10, "bold"), width=3, cursor="hand2",
                      command=dec, activebackground=CARD_H).pack(side=tk.LEFT)
            tk.Entry(c, textvariable=var, width=8, justify="center",
                     bg=CARD, fg=WHITE, font=("Segoe UI", 11, "bold"),
                     insertbackground=WHITE, relief="flat",
                     highlightbackground=BORDER, highlightthickness=1
                     ).pack(side=tk.LEFT, padx=2)
            tk.Button(c, text="+", bg=CARD, fg=ACCENT, relief="solid", bd=1,
                      font=("Segoe UI", 10, "bold"), width=3, cursor="hand2",
                      command=inc, activebackground=CARD_H).pack(side=tk.LEFT)

        def _rebuild_partitions():
            for w in parts_box.winfo_children():
                w.destroy()
            for pi, (sv, ev, _) in enumerate(partitions):
                is_sel = (pi == sel_part[0])
                bdr = ACCENT if is_sel else BORDER
                card = tk.Frame(parts_box, bg=CARD,
                                highlightbackground=bdr, highlightthickness=2)
                card.pack(fill=tk.X, pady=4)
                partitions[pi] = (sv, ev, card)
                def _sel(e, ii=pi):
                    sel_part[0] = ii
                    _rebuild_partitions()
                card.bind("<Button-1>", _sel)

                inner = tk.Frame(card, bg=CARD, padx=12, pady=8)
                inner.pack(fill=tk.X)
                inner.bind("<Button-1>", _sel)

                # header row
                hdr_row = tk.Frame(inner, bg=CARD)
                hdr_row.pack(fill=tk.X, pady=(0, 6))
                hdr_row.bind("<Button-1>", _sel)
                tk.Label(hdr_row, text=f"\u2728 Partition {pi+1}",
                         bg=ACCENT, fg=WHITE, font=("Segoe UI", 9, "bold"),
                         padx=8, pady=2).pack(side=tk.LEFT)
                if is_sel:
                    tk.Label(hdr_row, text="SELECTED", bg=CARD, fg=GRAY,
                             font=("Segoe UI", 8), padx=5).pack(side=tk.LEFT, padx=5)
                if len(partitions) > 1:
                    d_lbl = tk.Label(hdr_row, text="\U0001f5d1", bg=CARD, fg=RED,
                                     font=("Segoe UI", 12), cursor="hand2")
                    d_lbl.pack(side=tk.RIGHT)
                    d_lbl.bind("<Button-1>", lambda e, ii=pi: _remove_partition(ii))

                # wavelength row
                wl_row = tk.Frame(inner, bg=CARD)
                wl_row.pack(fill=tk.X)
                _make_wl_ctrl(wl_row, "Start Wavelength (nm)", sv)
                tk.Label(wl_row, text="\u2192", bg=CARD, fg=ACCENT,
                         font=("Segoe UI", 16, "bold")).pack(side=tk.LEFT, padx=8)
                _make_wl_ctrl(wl_row, "End Wavelength (nm)", ev)

            _sync_wave_vars()

        def _add_partition():
            sv = tk.IntVar(value=0)
            ev = tk.IntVar(value=0)
            partitions.append((sv, ev, None))
            sel_part[0] = len(partitions) - 1
            _rebuild_partitions()

        def _remove_partition(idx):
            if len(partitions) <= 1:
                return
            partitions.pop(idx)
            # reassign backward-compat vars
            old_cnt = getattr(self, vn['count'])
            for ri in range(len(partitions)+1, old_cnt+1):
                if hasattr(self, f"{vn['start']}{ri}"):
                    delattr(self, f"{vn['start']}{ri}")
                if hasattr(self, f"{vn['end']}{ri}"):
                    delattr(self, f"{vn['end']}{ri}")
            if sel_part[0] >= len(partitions):
                sel_part[0] = len(partitions) - 1
            _rebuild_partitions()

        def _apply_preset(s, e):
            idx = sel_part[0]
            if idx < len(partitions):
                partitions[idx][0].set(s)
                partitions[idx][1].set(e)

        # add-partition button
        ap_fr = tk.Frame(root_frame, bg=BG)
        ap_fr.pack(fill=tk.X, padx=15, pady=(3, 5))
        tk.Button(ap_fr, text="+ Add Partition", bg=ACCENT, fg="#ffffff",
                  font=("Segoe UI", 10, "bold"), relief="flat",
                  padx=15, pady=5, cursor="hand2", command=_add_partition,
                  activebackground=ACCENT, activeforeground="#ffffff"
                  ).pack(side=tk.RIGHT)

        # quick presets
        qp_fr = tk.Frame(root_frame, bg=BG)
        qp_fr.pack(fill=tk.X, padx=15, pady=(3, 15))
        tk.Label(qp_fr, text="Quick Presets (applies to selected partition):",
                 bg=BG, fg=GRAY, font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 4))
        qp_row = tk.Frame(qp_fr, bg=BG)
        qp_row.pack(fill=tk.X)
        for pname, ps, pe in [("Full Range", 1100, 2100),
                               ("OH Region (1100-2100)", 1100, 2100),
                               ("CH Region (1650-1850)", 1650, 1850),
                               ("NH Region (2000-2200)", 2000, 2200)]:
            tk.Button(qp_row, text=pname, bg=CARD, fg=GRAY,
                      font=("Segoe UI", 8), relief="solid", bd=1,
                      padx=8, pady=3, cursor="hand2",
                      activebackground=ACCENT, activeforeground="#ffffff",
                      command=lambda s=ps, e=pe: _apply_preset(s, e)
                      ).pack(side=tk.LEFT, padx=3)
        tk.Button(qp_row, text="Custom", bg=CARD, fg=ACCENT,
                  font=("Segoe UI", 8, "bold"), relief="solid", bd=1,
                  padx=8, pady=3, cursor="hand2",
                  activebackground=ACCENT, activeforeground="#ffffff"
                  ).pack(side=tk.LEFT, padx=3)

        # initialize with 1 partition
        _add_partition()

######################################## classification tab ######################################################

