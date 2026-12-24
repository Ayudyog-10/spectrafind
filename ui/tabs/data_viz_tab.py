# ui/tabs/data_viz_tab.py
# ═══════════════════════════════════════════════════════════════
# DataVizTabMixin: Data Visualization tab UI and methods
# (Q², R²pred, Score calculations)
# ═══════════════════════════════════════════════════════════════

import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter.filedialog import asksaveasfilename
import traceback
import numpy as np
import pandas as pd
from sklearn.cross_decomposition import PLSRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split, LeaveOneOut
from sklearn.metrics import r2_score
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas as rl_canvas
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk


from core import validation as va

class DataVizTabMixin:
    """Mixin providing create_data_visualization_tab() and related methods."""

    def create_data_visualization_tab(self):

        # 🎨 Premium Web-Inspired Palette
        APP_BG = "#F8FAFC"         # Slate 50
        CARD_BG = "#FFFFFF"        # White
        BORDER_COLOR = "#E2E8F0"   # Slate 200
        TEXT_MAIN = "#0F172A"      # Slate 900
        TEXT_MUTED = "#64748B"     # Slate 500
        PRIMARY = "#2563EB"        # Blue 600
        SUCCESS = "#16A34A"        # Green 600
        WARNING = "#EF4444"        # Red 500

        # 🛠 Main Frame (30/70 Split Layout)
        main_frame = tk.Frame(self.tab_data_visualization, bg=APP_BG)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(0, weight=2, uniform="main_split") # 40% Left (room for the controls beside the sidebar)
        main_frame.grid_columnconfigure(1, weight=3, uniform="main_split") # 60% Right

        # =====================================================
        # 🎛️ LEFT PANEL (Controls & Metrics)
        # =====================================================
        left_panel = tk.Frame(main_frame, bg=APP_BG)
        left_panel.grid(row=0, column=0, sticky="nswe", padx=(0, 10))

        # Helper to create flat, modern cards
        def create_card(parent, title):
            card = tk.Frame(parent, bg=CARD_BG, highlightbackground=BORDER_COLOR, highlightthickness=1)
            header = tk.Frame(card, bg="#F1F5F9", padx=15, pady=10)
            header.pack(fill=tk.X)
            tk.Label(header, text=title, bg="#F1F5F9", fg=TEXT_MAIN, font=("Segoe UI", 11, "bold")).pack(side=tk.LEFT)
            body = tk.Frame(card, bg=CARD_BG, padx=15, pady=15)
            body.pack(fill=tk.BOTH, expand=True)
            return card, body

        # Custom modern button function
        def flat_button(parent, text, command, bg_color):
            btn = tk.Button(
                parent, text=text, command=command, bg=bg_color, fg="white", 
                font=("Segoe UI", 10, "bold"), relief="flat", bd=0, padx=10, pady=8, cursor="hand2"
            )
            btn.bind("<Enter>", lambda e: btn.config(bg="#1E293B")) # Hover effect
            btn.bind("<Leave>", lambda e: btn.config(bg=bg_color))
            return btn

        # --- Card 1: Q² and R²pred Configuration ---
        q2r2_card, q2r2_body = create_card(left_panel, "📊 Q² and R²pred")
        q2r2_card.pack(fill=tk.X, pady=(0, 15))

        self.components_label = tk.Label(q2r2_body, text="Number of Components:", bg=CARD_BG, fg=TEXT_MAIN, font=("Segoe UI", 10, "bold"))
        self.components_label.pack(anchor="w", pady=(0, 5))

        self.components_entry = ttk.Entry(q2r2_body, font=("Segoe UI", 11))
        self.components_entry.pack(fill=tk.X, pady=(0, 15), ipady=4)

        self.btn_load = flat_button(q2r2_body, "▶ Calculate Q² & R²pred", self.calculate_q2_r2pred, PRIMARY)
        self.btn_load.pack(fill=tk.X, pady=(0, 15))

        # Metrics Display Box
        metrics_box = tk.Frame(q2r2_body, bg="#F8FAFC", bd=1, relief="solid", highlightbackground=BORDER_COLOR, highlightthickness=1)
        metrics_box.pack(fill=tk.X, pady=5)
        
        self.q2_label = tk.Label(metrics_box, text="Q² Value: ---", bg="#F8FAFC", fg=SUCCESS, font=("Segoe UI", 11, "bold"), pady=8)
        self.q2_label.pack(anchor="w", padx=10)
        
        ttk.Separator(metrics_box, orient="horizontal").pack(fill=tk.X, padx=10)
        
        self.r2_label = tk.Label(metrics_box, text="R²pred Value: ---", bg="#F8FAFC", fg=SUCCESS, font=("Segoe UI", 11, "bold"), pady=8)
        self.r2_label.pack(anchor="w", padx=10)

        # Warning Label (Initially hidden, matching original logic)
        self.warning_label = tk.Label(q2r2_body, text="", bg=CARD_BG, fg=WARNING, font=("Segoe UI", 10, "bold"))
        self.warning_label.pack(pady=(10, 0))
        self.warning_label.pack_forget()

        # --- Card 2: Score Controls ---
        score_ctrl_card, score_ctrl_body = create_card(left_panel, "📈 Score Processing")
        score_ctrl_card.pack(fill=tk.X)

        flat_button(score_ctrl_body, "📂 Load Data", self.load_score_data, TEXT_MUTED).pack(fill=tk.X, pady=(0, 10))
        flat_button(score_ctrl_body, "⚙️ Calculate Scores", self.calculate_scores, PRIMARY).pack(fill=tk.X, pady=(0, 10))
        flat_button(score_ctrl_body, "💾 Save to PDF", self.save_scores_to_pdf, SUCCESS).pack(fill=tk.X)

        # =====================================================
        # 📄 RIGHT PANEL (Score Results View)
        # =====================================================
        right_panel = tk.Frame(main_frame, bg=APP_BG)
        right_panel.grid(row=0, column=1, sticky="nswe", padx=(10, 0))

        title_lbl = tk.Label(right_panel, text="Score Results Output", bg=APP_BG, fg=TEXT_MAIN, font=("Segoe UI", 18, "bold"))
        title_lbl.pack(anchor="w", pady=(0, 15))

        # Output Card
        output_frame = tk.Frame(right_panel, bg=CARD_BG, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=2, pady=2)
        output_frame.pack(fill=tk.BOTH, expand=True)

        # Custom Scrollbar for Text Widget
        v_scroll = ttk.Scrollbar(output_frame, orient="vertical")
        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Text display window for scores (styled beautifully)
        self.score_text = tk.Text(
            output_frame, 
            font=("Consolas", 11), 
            bg="#F1F5F9",  # Soft slate background for readability
            fg=TEXT_MAIN, 
            bd=0, 
            relief="flat", 
            padx=15, 
            pady=15,
            yscrollcommand=v_scroll.set
        )
        self.score_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        v_scroll.config(command=self.score_text.yview)

        # Initial placeholder text (optional, but looks professional)
        self.score_text.insert(tk.END, ">> Ready for processing.\n>> Awaiting data load or calculation...\n")

    def save_scores_to_pdf(self):
        """Saves the scores in the text widget to a PDF and opens it."""
        try:
            # Open save dialog for the user to choose file location
            file_path = asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")])
            if not file_path:
                return  # User canceled the save dialog

            # Get the content from the score text widget
            scores_content = self.score_text.get("1.0", tk.END).strip()
            if not scores_content:
                messagebox.showwarning("No Data", "No scores data available to save.")
                return

            # Create PDF
            c = rl_canvas.Canvas(file_path, pagesize=letter)
            c.setFont("Helvetica", 12)

            # Write the text to the PDF
            c.drawString(72, 750, "Scores Data:")
            text_object = c.beginText(72, 730)
            text_object.setFont("Helvetica", 12)
            text_object.textLines(scores_content)

            c.drawText(text_object)
            c.showPage()
            c.save()

            # Open the PDF automatically
            os.startfile(file_path)

            messagebox.showinfo("Saved", f"Scores saved as PDF to {file_path}")

        except Exception as e:
            messagebox.showerror("Error", f"An error occurred while saving the PDF: {e}")

    def load_score_data(self):
        """Loads an Excel file and dynamically handles Single or Multi-Reference Date/Time/Actual/Predicted data."""

        try:
            file_path = filedialog.askopenfilename(
                title="Select Score Data File",
                filetypes=[("Excel files", "*.xlsx *.xls")]
            )
            if not file_path:
                return  # User cancelled

            # Read the Excel file (assuming first row is header or raw data)
            df = pd.read_excel(file_path)

            # Check if there are at least 4 columns (Date, Time, Act, Pred)
            if df.shape[1] < 4:
                messagebox.showerror("Invalid Format", "The file must have at least four columns: Date, Time, Actual, Predicted.")
                return

            # =====================================================
            # 1. DYNAMICALLY RENAME COLUMNS (Handles Multi-Output)
            # =====================================================
            num_pairs = (df.shape[1] - 2) // 2  # Calculate how many Act/Pred pairs exist
            new_columns = ["Date", "Time"]
            
            for i in range(num_pairs):
                suffix = f" {i+1}" if num_pairs > 1 else ""
                new_columns.extend([f"Actual{suffix}", f"Predicted{suffix}"])
                
            # If there are leftover junk columns at the end, name them generically
            for i in range(len(new_columns), df.shape[1]):
                new_columns.append(f"ExtraCol_{i}")

            df.columns = new_columns

            # =====================================================
            # 2. PARSE DATES SAFELY
            # =====================================================
            df["Date"] = pd.to_datetime(df["Date"], errors='coerce', dayfirst=True)

            if df["Date"].isna().any():
                messagebox.showwarning("Date Format Warning", "Some dates could not be parsed and were set as NaT (missing).")

            # Save DataFrame for reuse in calculate_scores
            self.score_df = df.copy()

            # =====================================================
            # 3. BUILD THE TERMINAL ASCII TABLE
            # =====================================================
            self.score_text.delete("1.0", tk.END)
            self.score_text.insert(tk.END, f">> Successfully loaded: {file_path.split('/')[-1]}\n")
            self.score_text.insert(tk.END, f">> Detected {num_pairs} Target Reference(s).\n\n")

            # Build Header Row
            header_str = f"{'DATE':<12} | {'TIME':<10} | "
            for i in range(num_pairs):
                suffix = f" {i+1}" if num_pairs > 1 else ""
                header_str += f"{'ACTUAL'+suffix:<10} | {'PREDICTED'+suffix:<12} | "
            
            self.score_text.insert(tk.END, header_str + "\n")
            self.score_text.insert(tk.END, "-" * len(header_str) + "\n")

            # Build Data Rows (Show first 50 rows to prevent lag if file is huge)
            display_limit = 50 
            for index, row in df.head(display_limit).iterrows():
                date_str = row['Date'].strftime("%d-%m-%Y") if pd.notnull(row['Date']) else "Invalid"
                time_str = str(row['Time'])[:8] # Truncate long times
                
                row_str = f"{date_str:<12} | {time_str:<10} | "
                
                for i in range(num_pairs):
                    suffix = f" {i+1}" if num_pairs > 1 else ""
                    # Format numbers to 4 decimal places if they are numeric
                    act_val = f"{row[f'Actual{suffix}']:.4f}" if isinstance(row[f'Actual{suffix}'], (int, float)) else str(row[f'Actual{suffix}'])
                    pred_val = f"{row[f'Predicted{suffix}']:.4f}" if isinstance(row[f'Predicted{suffix}'], (int, float)) else str(row[f'Predicted{suffix}'])
                    
                    row_str += f"{act_val:<10} | {pred_val:<12} | "
                    
                self.score_text.insert(tk.END, row_str + "\n")

            # If file is larger than the limit, add a notice at the bottom
            if len(df) > display_limit:
                self.score_text.insert(tk.END, "-" * len(header_str) + "\n")
                self.score_text.insert(tk.END, f"... and {len(df) - display_limit} more rows loaded in memory.\n")

        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"Failed to load the Excel file:\n{e}")

    def calculate_scores(self):
        """Calculates Precision, Accuracy (RMSEP), and SEP dynamically for all loaded targets."""

        try:
            # Check if data is loaded
            if not hasattr(self, 'score_df'):
                messagebox.showwarning("No Data", "Please load score data first.")
                return

            df = self.score_df

            # Identify actual/predicted column pairs dynamically
            actual_cols = [col for col in df.columns if str(col).startswith("Actual")]
            predicted_cols = [col for col in df.columns if str(col).startswith("Predicted")]

            if not actual_cols or not predicted_cols or len(actual_cols) != len(predicted_cols):
                messagebox.showerror("Format Error", "Mismatch or missing Actual/Predicted columns in the loaded data.")
                return

            # Make sure the text widget is editable
            if str(self.score_text["state"]) == "disabled":
                self.score_text.config(state="normal")

            self.score_text.insert(tk.END, "\n>> Calculating Scores...\n")
            self.score_text.insert(tk.END, "="*50 + "\n")

            # Loop through each target pair
            for act_col, pred_col in zip(actual_cols, predicted_cols):
                
                # Extract the target number (e.g., " 2" from "Actual 2")
                target_suffix = act_col.replace("Actual", "").strip()
                target_label = f"TARGET {target_suffix}" if target_suffix else "TARGET 1"

                # Drop rows with missing values for THIS specific pair
                pair_df = df.dropna(subset=[act_col, pred_col])

                if pair_df.empty:
                    self.score_text.insert(tk.END, f"[{target_label}] Skipped: No valid numeric data.\n")
                    self.score_text.insert(tk.END, "-"*50 + "\n")
                    continue

                # Numeric pairs only, dropped together so actual and predicted stay aligned
                nums = pd.DataFrame({"a": pd.to_numeric(pair_df[act_col], errors='coerce'),
                                     "p": pd.to_numeric(pair_df[pred_col], errors='coerce')}).dropna()
                actual, predicted = nums["a"].values, nums["p"].values
                if len(actual) < 2:
                    self.score_text.insert(tk.END, f"[{target_label}] Skipped: fewer than 2 numeric pairs.\n")
                    continue

                # Rows with the same reference value are treated as repeated measurements of one
                # check sample (the usual layout of a routine prediction log).
                r = va.regression_report(actual, predicted, sample_ids=np.round(actual, 10))[0]
                self.score_text.insert(tk.END, f"--- {target_label} ---\n")
                self.score_text.insert(tk.END, f"{'Measurements':<34}: {r['n']}\n")
                self.score_text.insert(tk.END, f"{'RMSEP':<34}: {r['rmsep']:.4f}\n")
                self.score_text.insert(tk.END, f"{'SEP (bias-corrected)':<34}: {r['sep']:.4f}\n")
                sig = (" (significant)" if r["bias_significant"] else " (not significant)") if "bias_t" in r else ""
                self.score_text.insert(tk.END, f"{'Bias (predicted - actual)':<34}: {r['bias']:.4f}{sig}\n")
                if "repeat_sd" in r:
                    self.score_text.insert(tk.END, f"{'Repeatability SD':<34}: {r['repeat_sd']:.4f}  "
                                                   f"(RSD {r['repeat_rsd']:.2f} %, {r['repeat_samples']} repeated reference values)\n")
                    self.score_text.insert(tk.END, "  Assumes rows with the same actual value are repeat measurements of one sample.\n")
                else:
                    self.score_text.insert(tk.END, f"{'Repeatability SD':<34}: N/A (no repeated reference values)\n")
                self.score_text.insert(tk.END, "-"*50 + "\n")

            # Scroll to the bottom to show newest results
            self.score_text.see(tk.END)

        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"Error calculating scores:\n{e}")

    def calculate_q2_r2pred(self):
        """Calculates Q² and R²pred natively supporting Single and Multi-Target References."""

        try:
            if getattr(self, 'data', None) is None:
                messagebox.showerror("Error", "No data loaded.")
                return

            # Get the number of components from the user input
            try:
                n_components = int(self.components_entry.get())
            except ValueError:
                messagebox.showerror("Error", "Please enter a valid integer for the number of components.")
                return

            Y_obs = self.reference_values  
            X = self.input_data 

            # Standardize X (mean=0, std=1)
            scaler = StandardScaler()
            X_standardized = scaler.fit_transform(X)

            # Split data into 80% training and 20% test set
            X_train, X_test, Y_train, Y_test = train_test_split(X_standardized, Y_obs, test_size=0.2, random_state=42)

            # Initialize Leave-One-Out Cross-Validation
            loo = LeaveOneOut()
            
            # 🚀 FIX 1: Make prediction array dynamically match the shape of Y_train (1D or 2D)
            Y_pred_loo = np.zeros_like(Y_train, dtype=float)

            for train_idx, test_idx in loo.split(X_train):
                X_train_loo, X_test_loo = X_train[train_idx], X_train[test_idx]
                Y_train_loo = Y_train[train_idx]

                # Train PLS Regression model
                pls = PLSRegression(n_components=n_components)
                pls.fit(X_train_loo, Y_train_loo)

                # 🚀 FIX 2: Remove .flatten() so multi-output arrays slide perfectly into their slots
                Y_pred_loo[test_idx] = pls.predict(X_test_loo)

            # 🚀 FIX 3: Use sklearn's r2_score. It automatically averages multi-target scores!
            Q2 = r2_score(Y_train, Y_pred_loo)

            # Train final PLS model on entire training set
            pls_final = PLSRegression(n_components=n_components)
            pls_final.fit(X_train, Y_train)

            # Predict test set
            Y_pred_test = pls_final.predict(X_test)

            # Calculate R²pred
            R2_pred = r2_score(Y_test, Y_pred_test)

            print(f"Q² Value (Global Average): {Q2:.4f}")
            print(f"R²pred Value (Global Average): {R2_pred:.4f}")

            # Determine color based on discrepancy
            discrepancy = abs(Q2 - R2_pred)
            if discrepancy > 0.1:  # Significant difference indicates possible overfitting
                color = "#EF4444"  # Modern Red
                warning_text = "⚠️ Possible Overfitting Detected!"
                self.warning_label.config(text=warning_text, fg=color)
                self.warning_label.pack(pady=(10, 0))  # Show warning
            else:
                color = "#16A34A"  # Modern Green
                self.warning_label.pack_forget()  # Hide warning if no overfitting

            # Update labels with color coding
            self.q2_label.config(text=f"Q² Value: {Q2:.4f}", fg=color)
            self.r2_label.config(text=f"R²pred Value: {R2_pred:.4f}", fg=color)

        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"An error occurred: {e}")

###################################################### end of data_visualization_tab #############################

