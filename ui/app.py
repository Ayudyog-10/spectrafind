# ui/app.py
# ═══════════════════════════════════════════════════════════════
# CalibrationApp: Main application orchestrator class
# Composes all tab mixins via multiple inheritance
# ═══════════════════════════════════════════════════════════════

import os
import re
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import traceback
import numpy as np
import pandas as pd
import joblib
import pickle
from scipy.signal import savgol_filter
from sklearn.decomposition import PCA
from sklearn.metrics import r2_score, mean_squared_error

from config.constants import BACKGROUND_COLOR
from config.settings import get_asset_path
from auth.license_window import LicenceGate
from core import model_store, readers
from core import processing as pr
from core import validation as va

# Import all tab mixins
from ui.styles import StylesMixin
from ui.assistant import AssistantMixin
from ui.help import HelpMixin
from ui.data_editor import DataEditorMixin
from ui.tabs.load_data_tab import LoadDataTabMixin
from ui.tabs.preprocessing_tab import PreprocessingTabMixin
from ui.tabs.classification_tab import ClassificationTabMixin
from ui.tabs.explorative_tab import ExplorativeTabMixin
from ui.tabs.cluster_tab import ClusterTabMixin
from ui.tabs.linear_graph_tab import LinearGraphTabMixin
from ui.tabs.model_tab import ModelTabMixin
from ui.tabs.data_viz_tab import DataVizTabMixin
from ui.tabs.statistical_test_tab import StatisticalTestTabMixin
from ui.tabs.validation_tab import ValidationTabMixin
from ui.shell import ShellMixin
from ui import theme
import ui.tabs.load_data_tab, ui.tabs.preprocessing_tab, ui.tabs.classification_tab, ui.tabs.explorative_tab  # noqa: E401
import ui.tabs.cluster_tab, ui.tabs.linear_graph_tab, ui.tabs.model_tab, ui.tabs.data_viz_tab  # noqa: E401
import ui.tabs.statistical_test_tab, ui.tabs.validation_tab  # noqa: E401


class CalibrationApp(
    StylesMixin,
    ShellMixin,
    AssistantMixin,
    HelpMixin,
    DataEditorMixin,
    LoadDataTabMixin,
    PreprocessingTabMixin,
    ClassificationTabMixin,
    ExplorativeTabMixin,
    ClusterTabMixin,
    LinearGraphTabMixin,
    ModelTabMixin,
    DataVizTabMixin,
    StatisticalTestTabMixin,
    ValidationTabMixin,
):
    """
    Main SpectraFind application.
    
    Inherits from all tab mixins to compose the full UI.
    Each mixin provides create_*_tab() and related event handler methods.
    All mixins share state through `self.*` attributes on this single instance.
    """

    def __init__(self, root):
        self.root = root
        self.root.title("SpectraFind")
        # Set window dimensions
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        self.root.geometry(f"{int(screen_width * 0.9)}x{int(screen_height * 0.9)}")
        self.theme_choice = theme.load_preference()
        theme.set_mode(self.theme_choice)
        theme.install(root, [sys.modules[n] for n in list(sys.modules) if n.startswith("ui.tabs.")])
        # Bind close event
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Configure grid layout
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        # Apply styles: the legacy style code (colours remapped by the theme), then the theme's own ttk styles
        self.configure_styles()
        theme.base_styles(self.style)

        # Licence check last: it may start the main app straight away (valid licence, works offline).
        self.licence_state = None
        try:
            self.licence_gate = LicenceGate(self.root, self)
        except FileNotFoundError as e:
            messagebox.showerror("SpectraFind", str(e))
            self.root.destroy()
            raise SystemExit(1)

    def initialize_main_app(self):
        self.build_shell()
        self.create_tabs()
        self.refresh_licence_card()
        theme.polish(self.shell)
        self.show_page(self.tab_load_data)
        self._on_page_changed()

    def create_tabs(self):
        workflow_label = self.add_section("Workflow")
        self.tab_load_data = self.add_page(
            "Load data", "Import spectra and reference values, then set the reference, spectrum and sample-ID columns.", 1)
        self.create_load_data_tab()
        self.tab_preprocessing = self.add_page(
            "Preprocess", "Correct scatter and baseline, smooth and differentiate. Every step is recorded and replayed "
            "exactly when the model predicts.", 2)
        self.create_preprocessing_tab()
        self.tab_Explorative_Methods = self.add_page(
            "Explore", "Look at scores, loadings and outliers before building a model.", 3)
        self.create_Explorative_Methods_tab()
        model_frame = self.add_page(
            "Build model", "PLS, ANN, KNN, SVM, XGBoost, random forest, decision tree or linear regression, with "
            "sample-grouped test sets and cross-validation.", 4)
        self.tab_model = model_frame
        self.create_model_tab()
        self.tab_model_page = model_frame
        self.tab_validation = self.add_page(
            "Validate", "ICH Q2(R2) validation of a saved model against acceptance criteria locked before any result "
            "is seen.", 5)
        self.create_validation_tab()
        self.tab_predict = self.add_page(
            "Predict", "Run a saved model on new spectra, with out-of-model checks on every result.", 6)
        self.create_predict_tab()

        self.add_section("Analysis tools")
        self.tab_classification = self.add_page(
            "Classification", "SIMCA, DD-SIMCA identification, LDA, KNN, SVM and other classifiers.")
        self.create_classification_tab()
        self.cluster_analysis_tab = self.add_page(
            "Cluster analysis", "K-means and hierarchical clustering of the loaded spectra.")
        self.create_cluster_analysis_tab()
        self.tab_data_visualization = self.add_page(
            "Model scores", "Q², R²pred and leave-one-out cross-validation plots.")
        self.create_data_visualization_tab()
        self.linear_graph_tab = self.add_page(
            "Correlation plot", "Absorbance at one wavelength against the reference values.")
        self.create_linear_graph_tab()
        self.tab_statistical_test = self.add_page(
            "Statistical tests", "t-tests, variance tests (F, Levene, Bartlett), normality and contingency analysis on an Excel table.")
        self.create_statistical_test_tab()

        # Assistant: added last so page numbers stay stable; shown first in the sidebar
        anchor = self.add_section("Assistant", before=workflow_label)
        self.tab_assistant = self.add_page(
            "AI assistant", "Drop in data and describe the goal: the assistant plans the analysis, runs SpectraFind's own "
            "validated functions and asks you to approve every step that changes anything.",
            nav_label="AI assistant", nav_before=workflow_label, eyebrow="AI ASSISTANT")
        self.create_assistant_tab()
        anchor.pack_configure(pady=(6, 4))

        self.add_section("Help")
        self.tab_help = self.add_page(
            "Help & manual", "The user manual, frequently asked questions and support. Press F1 on any page for its help.",
            nav_label="Help & manual", eyebrow="HELP")
        self.create_help_tab()
        self.root.after(8000, lambda: self.help_check_updates(silent=True))

        # Initialize data-related variables
        self.initialize_data_variables()
    
    def initialize_data_variables(self):
        """Initialize variables related to data processing and modeling."""
        self.input_data = None
        self.wavelengths = None
        self.model = None
        self.test_data = None
        self.predicted_data = None
        self.coefficients = None
        self.legend_start_idx = 0
        self.check_ref = 0
        self.check_dark = 0
        self.monitoring = False
        self.liquid_bulb_state = False  # Track liquid bulb state

        # === BACKUP: Store original data for "Reset to Original" ===
        self.original_input_data = None
        self.original_reference_values = None
        self.original_wavelengths = None
        self.data_status = "RAW"  # Tracks current processing state
        self.sample_ids = None            # optional sample ID per row (replicates share an ID)
        self.original_sample_ids = None
        self.recipe = None                # processing actually applied to input_data (core/processing.py)

        df_wave = pd.read_excel(get_asset_path("wavelength_real.xlsx"))
        self.wavelengths = df_wave["Wavelength"].values
        
        # Data tables
        self.data_table1 = None
        self.data_table2 = None
        self.data_table3 = None
        self.final = None

        # Descriptive statistics
        self.reference_values_Descriptive = None
        
        # Models and scalers
        self.scaler_pls, self.model_pls = None, None
        self.scaler_ann, self.model_ann = None, None
        self.scaler_svm, self.svm_model = None, None
        self.scaler_rf, self.rf_model = None, None
        self.scaler_dt, self.dt_model = None, None
        self.scaler_lr, self.lr_model = None, None

        # Statistical test data
        self.reference_values_statistical = None
        self.predicted_values_statistical = None
        self.data_statistical = None

    def test_universal_model(self):
        """Predict new spectra with a saved model; flags spectra outside the model (T²/Q) and,
        when the file holds reference values, reports independent validation statistics."""
        try:
            model_path = filedialog.askopenfilename(
                filetypes=[("SpectraFind model", "*.sfmodel"), ("Old model files", "*.joblib *.pkl")],
                title="Select Trained Model File")
            if not model_path:
                return
            if model_path.lower().endswith(model_store.EXTENSION):
                self._predict_with_package(model_store.load(model_path))
                return
            if not messagebox.askyesno(
                    "Old model file",
                    "Old .pkl/.joblib model files can run program code when opened. Only open a file you created "
                    "yourself.\n\nOld files also have no out-of-model check. Rebuild and save the model as "
                    ".sfmodel when you can.\n\nOpen this file?", icon="warning"):
                return
            self._predict_legacy(model_store.load_legacy(model_path))
        except model_store.ModelFileError as e:
            messagebox.showerror("Model file refused", str(e))
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred during testing:\n{e}")
            traceback.print_exc()

    def _read_prediction_file(self, pkg, paths=None):
        """Spectra in any supported format, aligned to the model's wavelengths. Returns (info, raw, path, notes)."""
        if not paths:
            paths = filedialog.askopenfilenames(filetypes=readers.FILETYPES,
                                                title="Select spectra to predict (files of any supported format, or a ZIP)")
        if not paths:
            return None
        s = readers.read(list(paths))
        raw, note = readers.align_to_model(s, pkg["manifest"], pkg["recipe"]["input_columns"])
        info = s.meta.copy().reset_index(drop=True) if s.meta is not None else pd.DataFrame(index=range(s.n))
        if readers.has_real_names(s) and not any(re.search(r"sample|^id$|name", str(c), re.I) for c in info.columns):
            info.insert(0, "SampleID", s.names)
        if len(set(s.sources)) > 1:
            info.insert(min(1, info.shape[1]), "File", [os.path.basename(f) for f in s.sources])
        path = paths[0] if len(paths) == 1 else f"{len(paths)} files"
        return info, raw, path, [n for n in s.notes if "spectra x" not in n][:6] + [note]

    def predict_from(self, paths=None, folder=False):
        """Predict page: choose a model, then spectra (files, a ZIP or a folder)."""
        try:
            model_path = filedialog.askopenfilename(filetypes=[("SpectraFind model", "*.sfmodel")],
                                                    title="Select the model (.sfmodel)")
            if not model_path:
                return
            pkg = model_store.load(model_path)
            if folder and not paths:
                d = filedialog.askdirectory(title="Folder of spectra to predict")
                if not d:
                    return
                paths = [d]
            self._predict_with_package(pkg, paths)
        except model_store.ModelFileError as e:
            messagebox.showerror("Model file refused", str(e))
        except readers.ReadError as e:
            messagebox.showerror("Spectra not read", str(e))
        except Exception as e:                       # noqa: BLE001
            messagebox.showerror("Error", f"An error occurred during prediction:\n{e}")
            traceback.print_exc()

    def _predict_with_package(self, pkg, paths=None):
        man, recipe = pkg["manifest"], pkg["recipe"]
        model, scaler, le, om = pkg["model"], pkg["scaler"], pkg["label_encoder"], pkg["outlier_model"]
        try:
            got = self._read_prediction_file(pkg, paths)
        except readers.ReadError as e:
            messagebox.showerror("Spectra not read", str(e))
            return
        if got is None:
            return
        info, raw, path, read_notes = got
        if np.isnan(raw).any():
            messagebox.showerror("Error", "Some spectra have empty or non-numeric values.")
            return

        X = pr.apply_recipe(recipe, raw)
        Xm = scaler.transform(X) if scaler is not None else X
        pred = np.asarray(model.predict(Xm))
        task = man.get("task", "regression")
        if task == "classification" and le is not None and hasattr(le, "inverse_transform") and pred.ndim == 1:
            pred = le.inverse_transform(pred.astype(int))
        pred2 = pred.reshape(len(pred), -1)
        names = man.get("targets") or [f"Reference {i + 1}" for i in range(pred2.shape[1])]
        out = info.copy().reset_index(drop=True)
        for j in range(pred2.shape[1]):
            label = "Predicted class" if task == "classification" else "Predicted"
            out[f"{label} ({names[j]})" if pred2.shape[1] > 1 else label] = pred2[:, j]

        lines = [f"Model: {man.get('model_name')} ({man.get('software')}, saved {man.get('created')})",
                 f"Spectra: {path}"] + [f"  {n}" for n in read_notes] + [
                 f"Preprocessing replayed: {pr.describe(recipe)}", f"Spectra predicted: {len(pred2)}"]
        if om is not None:
            d = om.evaluate(Xm)
            out["Hotelling T2"] = d["t2"]
            out["Q residual"] = d["q"]
            out["T2 limit 95%"] = d["t2_limit"]
            out["Q limit 95%"] = d["q_limit"]
            out["Within model"] = np.where(d["outside"], "NO - investigate", "yes")
            n_out = int(d["outside"].sum())
            lines.append(f"Outside the model (T² or Q above the 95 % limit): {n_out}")
            if n_out:
                lab = info.iloc[:, 0].astype(str).tolist() if info.shape[1] else [str(i + 1) for i in range(len(pred2))]
                rows = ", ".join(lab[i] for i in np.flatnonzero(d["outside"])[:30])
                lines.append(f"  Spectra: {rows}{' …' if n_out > 30 else ''}")
                lines.append("  Do not use these predictions without investigation: the spectra contain variation "
                             "the calibration did not cover.")
        else:
            lines.append("This model file has no out-of-model limits.")

        # Independent validation when reference values are in the file
        report = None
        num_info = [c for c in info.columns if pd.to_numeric(info[c], errors="coerce").notna().all()]
        txt_info = [c for c in info.columns if c not in num_info]
        if task == "regression" and len(num_info) >= pred2.shape[1]:
            ref_cols = num_info[-pred2.shape[1]:]
            id_col = txt_info[0] if txt_info else None
            if messagebox.askyesno(
                    "Reference values found",
                    f"Compare the predictions with the reference values in column(s) {', '.join(map(str, ref_cols))}?"
                    + (f"\n\nRows with the same '{id_col}' are treated as replicate scans of one sample." if id_col else "")):
                ref = info[ref_cols].to_numpy(dtype=float)
                ids = info[id_col].astype(str).values if id_col is not None else None
                keep = ~d["outside"] if om is not None else np.ones(len(ref), bool)
                v = man.get("validation") or {}
                if keep.sum() < 3:
                    lines += ["", "Independent validation: fewer than 3 spectra inside the model, not calculated."]
                else:
                    report = va.regression_report(ref[keep], pred2[keep].astype(float), None if ids is None else ids[keep])
                    lines += ["", va.format_regression(report, "Independent validation (this file)",
                                                       "sample ID" if id_col else None, names)]
                    if (~keep).any():
                        lines.append(f"{int((~keep).sum())} spectra outside the model were excluded from these statistics.")
                if v.get("test"):
                    lines.append("\nFor comparison, test set when the model was built: " +
                                 "; ".join(f"RMSEP {r['rmsep']:.4f}, bias {r['bias']:.4f}" for r in v["test"]))
        elif task == "classification" and info.shape[1]:
            pass

        save_path = filedialog.asksaveasfilename(defaultextension=".xlsx",
                                                 filetypes=[("Excel files", "*.xlsx"), ("CSV files", "*.csv")],
                                                 title="Save Predictions")
        if save_path:
            text = "\n".join(lines)
            if save_path.lower().endswith(".csv"):
                out.to_csv(save_path, index=False)
                with open(os.path.splitext(save_path)[0] + "_report.txt", "w", encoding="utf-8") as f:
                    f.write(text)
            else:
                with pd.ExcelWriter(save_path) as xw:
                    out.to_excel(xw, sheet_name="Predictions", index=False)
                    pd.DataFrame({"Report": text.split("\n")}).to_excel(xw, sheet_name="Report", index=False)
            lines.append(f"\nSaved to {save_path}")
        self._show_report("Prediction results", "\n".join(lines), "Prediction and Validation Report")

    def _predict_legacy(self, model_data):
        """Old .pkl/.joblib packages: previous behaviour (no recipe, no out-of-model check)."""
        try:
            # Extract saved package data safely
            model = model_data.get("model")
            scaler = model_data.get("scaler")
            label_encoder = model_data.get("label_encoder") # Will be None for Regression
            column_indices = model_data.get("column_indices", [])
            preprocess_position = model_data.get("preprocess_position", "None")
            preprocess_method = model_data.get("preprocess_method", "None")
            preprocess_pipeline = model_data.get("preprocess_pipeline", [])  # NEW: ordered list
            sg_parameters = model_data.get("sg_parameters", None)
            pca_model = model_data.get("pca_model", None)
            num_pcs = model_data.get("num_pcs", None)

            if model is None:
                messagebox.showerror("Error", "Model could not be loaded from the file.")
                return

            steps_txt = " ".join(map(str, preprocess_pipeline or [preprocess_method])).upper()
            if "PCA" in steps_txt or "MSC" in steps_txt:
                messagebox.showwarning(
                    "Old model file",
                    "This old model uses PCA or MSC preprocessing. Old files do not store the values fitted on the "
                    "calibration data, so they are recalculated from the new spectra and the predictions are "
                    "unreliable. Rebuild and save the model in this version.")

            # ==================================================
            # 2️⃣ LOAD SPECTRAL DATA
            # ==================================================
            spectral_path = filedialog.askopenfilename(
                filetypes=[("Excel files", "*.xlsx"), ("CSV files", "*.csv")],
                title="Select Spectral Data for Prediction"
            )
            
            if not spectral_path:
                return

            if spectral_path.endswith(".csv"):
                input_data = pd.read_csv(spectral_path).values
            else:
                input_data = pd.read_excel(spectral_path).values

            # ==================================================
            # 3️⃣ PREPROCESS FUNCTION WRAPPER
            # ==================================================
            def apply_preprocess(data):
                # --- Helper: Apply Savitzky-Golay ---
                def apply_sg(input_data):
                    if sg_parameters is None:
                        raise ValueError("SG parameters missing in model file.")
                    poly_order = sg_parameters["poly_order"]
                    window_size = sg_parameters["window_size"]
                    return savgol_filter(input_data, window_length=window_size, polyorder=poly_order, axis=1)

                # --- Helper: Apply PCA ---
                def apply_pca(input_data):
                    temp_pca = PCA(n_components=num_pcs)
                    return temp_pca.fit_transform(input_data)

                # --- Method dispatch map ---
                def _apply_single_step(step_name, data):
                    """Apply a single preprocessing step by name."""
                    s = step_name.strip().upper()
                    if s == "NONE":          return data
                    elif s == "SNV":         return self.snv(data)
                    elif s == "MSC":
                        msc_data, _ = self.msc(data)
                        return msc_data
                    elif s in ("SG", "SAVITZKY-GOLAY"):
                        return apply_sg(data)
                    elif s in ("1ST DERIV", "1D DERIVATIVE"):
                        return self.first_derivative(data)
                    elif s in ("2ND DERIV", "2D DERIVATIVE"):
                        return self.second_derivative(data)
                    elif s == "MEAN CENTERING": return self.mean_centering(data)
                    elif s == "MAX NORM":    return self.maximum_normalization(data)
                    elif s == "AREA NORM":   return self.area_normalization(data)
                    elif s == "UNIT VECTOR": return self.unit_vector_normalization(data)
                    elif s == "PCA":         return apply_pca(data)
                    # Legacy aliases (backward compatibility with old saved models)
                    elif s == "1D":          return self.first_derivative(data)
                    elif s == "2D":          return self.second_derivative(data)
                    elif s == "1D DERIV":    return self.first_derivative(data)
                    elif s == "2D DERIV":    return self.second_derivative(data)
                    else:
                        print(f"[Warning] Unknown preprocessing step: '{step_name}', skipping.")
                        return data

                # Prefer preprocess_pipeline (ordered list) from new saves
                # Fall back to string parsing for backward compatibility
                if preprocess_pipeline:
                    steps = preprocess_pipeline
                else:
                    method = str(preprocess_method).strip()
                    if method == "None":
                        return data
                    steps = [s.strip() for s in method.split("+") if s.strip()]

                # Dynamic pipeline: apply each step sequentially
                for step in steps:
                    data = _apply_single_step(step, data)
                return data

            # ==================================================
            # 4️⃣ PIPELINE EXECUTION
            # ==================================================
            working_data = input_data.copy()

            # --- PREPROCESS BEFORE ---
            if preprocess_method != "None" and preprocess_position == "before":
                working_data = apply_preprocess(working_data)

            # --- COLUMN SLICING ---
            if column_indices:
                try:
                    working_data = working_data[:, column_indices]
                except IndexError:
                    messagebox.showerror("Error", "Test data has fewer columns than the training data requires. Ensure spectral shapes match.")
                    return

            # --- PREPROCESS AFTER ---
            if preprocess_method != "None" and preprocess_position == "after":
                working_data = apply_preprocess(working_data)

            # --- SCALING ---
            if scaler is not None:
                working_data = scaler.transform(working_data)

            # ==================================================
            # 5️⃣ PREDICTION & DECODING (UPDATED FOR MULTI-OUTPUT)
            # ==================================================
            if hasattr(model, 'predict'):
                predictions = model.predict(working_data)
                predictions = np.array(predictions)
                
                is_classification = False
                
                # Decoding logic (Only fires if it's a single-target Classification model)
                if label_encoder is not None and hasattr(label_encoder, 'inverse_transform'):
                    if predictions.ndim == 1 or (predictions.ndim == 2 and predictions.shape[1] == 1):
                        predictions = label_encoder.inverse_transform(predictions.flatten())
                        is_classification = True
                    else:
                        messagebox.showwarning("Warning", "Multi-output classification decoding is not supported. Raw numeric classes will be saved.")
            else:
                raise ValueError("Model object does not have a predict() function.")

            # ==================================================
            # 6️⃣ SAVE RESULTS (UPDATED FOR MULTI-OUTPUT)
            # ==================================================
            save_path = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                filetypes=[("Excel files", "*.xlsx"), ("CSV files", "*.csv")],
                title="Save Predictions"
            )

            if save_path:
                # --- FIX: Handle 1D (Single Output) vs 2D (Multi Output) ---
                if predictions.ndim == 1 or (predictions.ndim == 2 and predictions.shape[1] == 1):
                    # Single Target
                    col_name = "Predicted Class" if is_classification else "Predicted Value"
                    df = pd.DataFrame(predictions.flatten(), columns=[col_name])
                else:
                    # Multiple Targets
                    num_targets = predictions.shape[1]
                    col_names = [f"Predicted Value {i+1}" for i in range(num_targets)]
                    df = pd.DataFrame(predictions, columns=col_names)

                # Save to file
                if save_path.endswith(".csv"):
                    df.to_csv(save_path, index=False)
                else:
                    df.to_excel(save_path, index=False)

                messagebox.showinfo(
                    "Success",
                    f"Prediction Completed Successfully\n\n"
                    f"Preprocess: {preprocess_method}\n"
                    f"Position: {preprocess_position if preprocess_method!='None' else 'N/A'}"
                )

        except Exception as e:
            messagebox.showerror("Error", f"An error occurred during testing:\n{e}")
            traceback.print_exc()


    # ==========================================================
    # SAVE DATA BUTTON
    # ==========================================================
    def save_data(self, data, title):
        file_path = filedialog.asksaveasfilename(title=title, defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
        if file_path:
            df = pd.DataFrame(data)
            df.to_excel(file_path, index=False)
            messagebox.showinfo("Success", f"{title} successfully saved.")        

    # ==========================================================
    # APP CLOSING FUNCTION
    # ==========================================================
    def on_closing(self):
        """Ask before quitting. The licence lives on this computer, so nothing needs releasing."""
        if messagebox.askokcancel("Quit", "Do you want to quit?"):
            self.root.quit()
            self.root.destroy()
