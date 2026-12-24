# ui/tabs/statistical_test_tab.py
# ═══════════════════════════════════════════════════════════════
# StatisticalTestTabMixin: Statistical Test tab UI and methods
# (t-tests, F-test, Levene, Bartlett, KS, scatter plots)
# ═══════════════════════════════════════════════════════════════

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import traceback
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import r2_score, mean_squared_error
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk


class StatisticalTestTabMixin:
    """Mixin providing create_statistical_test_tab() and related methods."""

    def create_statistical_test_tab(self):

        # 🎨 Premium Web-Inspired Palette
        APP_BG = "#F8FAFC"         # Slate 50
        CARD_BG = "#FFFFFF"        # White (Left panel controls)
        GRAPH_BG = "#F1F5F9"       # Slate 100 (Slightly darker for the graph frame)
        BORDER_COLOR = "#E2E8F0"   # Slate 200
        TEXT_MAIN = "#0F172A"      # Slate 900
        TEXT_MUTED = "#64748B"     # Slate 500
        PRIMARY = "#2563EB"        # Blue 600

        # 🛠 Main Frame (30/70 Split Layout)
        main_frame = tk.Frame(self.tab_statistical_test, bg=APP_BG)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(0, weight=2, uniform="main_split") # 40% Left (room for the controls beside the sidebar)
        main_frame.grid_columnconfigure(1, weight=3, uniform="main_split") # 60% Right

        # =====================================================
        # 🎛️ LEFT PANEL (Controls & Text Results)
        # =====================================================
        left_panel = tk.Frame(main_frame, bg=APP_BG)
        left_panel.grid(row=0, column=0, sticky="nswe", padx=(0, 10))

        def create_card(parent, title):
            card = tk.Frame(parent, bg=CARD_BG, highlightbackground=BORDER_COLOR, highlightthickness=1)
            header = tk.Frame(card, bg="#F8FAFC", padx=15, pady=10)
            header.pack(fill=tk.X)
            tk.Label(header, text=title, bg="#F8FAFC", fg=TEXT_MAIN, font=("Segoe UI", 11, "bold")).pack(side=tk.LEFT)
            body = tk.Frame(card, bg=CARD_BG, padx=15, pady=15)
            body.pack(fill=tk.BOTH, expand=True)
            return card, body

        def flat_button(parent, text, command, bg_color):
            btn = tk.Button(
                parent, text=text, command=command, bg=bg_color, fg="white", 
                font=("Segoe UI", 10, "bold"), relief="flat", bd=0, padx=10, pady=8, cursor="hand2"
            )
            btn.bind("<Enter>", lambda e: btn.config(bg="#1E293B")) # Hover effect
            btn.bind("<Leave>", lambda e: btn.config(bg=bg_color))
            return btn

        # --- Card 1: Test Configuration ---
        config_card, config_body = create_card(left_panel, "⚙️ Test Configuration")
        config_card.pack(fill=tk.X, pady=(0, 15))

        flat_button(config_body, "📂 Load Excel File", self.load_excel_file_statistical, TEXT_MUTED).pack(fill=tk.X, pady=(0, 15))

        tk.Label(config_body, text="Select Statistical Test:", bg=CARD_BG, fg=TEXT_MAIN, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 5))

        self.test_options = [
            "Equality of Means: Paired t-test",
            "Equality of Means: Equal Variance t-test",
            "Equality of Means: Unequal Variance t-test",
            "Equality of Variances: F-test",
            "Equality of Variances: Levene's test",
            "Equality of Variances: Bartlett’s test",
            "Normality: Kolmogorov-Smirnov test",
            "Normality: Mardia’s test of multivariate normality",
            "Contingency Analysis",
            "Reference vs Predicted: Scatter Plot" 
        ]

        self.test_choice = ttk.Combobox(config_body, values=self.test_options, state="readonly", font=("Segoe UI", 10))
        self.test_choice.pack(fill=tk.X, pady=(0, 15), ipady=4)
        self.test_choice.current(0)

        flat_button(config_body, "▶ Run Test", self.run_selected_test, PRIMARY).pack(fill=tk.X)

        # --- Card 2: Results Summary ---
        results_card, results_body = create_card(left_panel, "📝 Test Results")
        results_card.pack(fill=tk.BOTH, expand=True)

        self.results_text = tk.Label(
            results_body, 
            text="Run a test to see results here...", 
            bg=CARD_BG, 
            fg=TEXT_MUTED, 
            font=("Segoe UI", 10), 
            justify="left", 
            anchor="nw", 
            wraplength=350 
        )
        self.results_text.pack(fill=tk.BOTH, expand=True)

        # =====================================================
        # 📈 RIGHT PANEL (Graphical Output - Slightly Darker)
        # =====================================================
        right_panel = tk.Frame(main_frame, bg=APP_BG)
        right_panel.grid(row=0, column=1, sticky="nswe", padx=(10, 0))

        title_lbl = tk.Label(right_panel, text="Graphical Results", bg=APP_BG, fg=TEXT_MAIN, font=("Segoe UI", 18, "bold"))
        title_lbl.pack(anchor="w", pady=(0, 15))

        # --- Plot Card (Using GRAPH_BG) ---
        self.plot_frame = tk.Frame(right_panel, bg=GRAPH_BG, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=10, pady=10)
        self.plot_frame.pack(fill=tk.BOTH, expand=True)

        # Matplotlib Figure Initialization
        self.figure_stats = Figure(figsize=(6, 4), dpi=100)
        self.figure_stats.patch.set_facecolor(GRAPH_BG) # Match modern darker background

        self.ax_stats = self.figure_stats.add_subplot(111)
        self.ax_stats.set_facecolor(GRAPH_BG) # Make plot area match
        self.ax_stats.set_title('Test Visualization', fontsize=12, fontweight="bold", color=TEXT_MAIN)
        self.ax_stats.set_xlabel('Wavelength (nm)', fontsize=10, fontweight="bold", color=TEXT_MUTED)
        self.ax_stats.set_ylabel('Absorbance', fontsize=10, fontweight="bold", color=TEXT_MUTED)

        # Clean up axes & add Premium White Gridlines
        self.ax_stats.spines["bottom"].set_color(BORDER_COLOR)
        self.ax_stats.spines["left"].set_color(BORDER_COLOR)
        self.ax_stats.spines["top"].set_visible(False)
        self.ax_stats.spines["right"].set_visible(False)
        
        # White grid lines on a light gray background look very sharp!
        self.ax_stats.grid(True, linestyle="-", color="#FFFFFF", linewidth=1.5)

        # 🛠️ Toolbar Frame
        toolbar_container = tk.Frame(self.plot_frame, bg=GRAPH_BG)
        toolbar_container.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))

        # 🖼️ Canvas
        self.canvas_stats = FigureCanvasTkAgg(self.figure_stats, master=self.plot_frame)
        self.canvas_stats.draw()
        self.canvas_stats.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.toolbar_stats = NavigationToolbar2Tk(self.canvas_stats, toolbar_container)
        self.toolbar_stats.update()
        
        # Override toolbar background to match the darker frame
        self.toolbar_stats.config(background=GRAPH_BG)
        for button in self.toolbar_stats.winfo_children():
            button.config(background=GRAPH_BG)

    def load_excel_file_statistical(self):
        # Open file dialog to select an Excel file
        file_path_statistical = filedialog.askopenfilename(
            title="Select Excel File",
            filetypes=(("Excel files", "*.xlsx"), ("All files", "*.*"))
        )

        if file_path_statistical:  # Check if a file was selected
            try:
                self.data_statistical = pd.read_excel(file_path_statistical)
                self.reference_values_statistical = self.data_statistical.iloc[:, 0]
                self.predicted_values_statistical = self.data_statistical.iloc[:, 1]
                self.results_text.config(text="File loaded successfully!")
                messagebox.showinfo("Success", "Data successfully loaded.")
            except Exception as e:
                self.results_text.config(text=f"Error loading file: {e}")

    def run_selected_test(self):
        if self.reference_values_statistical is None or self.predicted_values_statistical is None:
            self.results_text.config(text="Please load an Excel file first.")
            return

        test_selected = self.test_choice.get()
        results = ""
        
        try:
            if test_selected == "Equality of Means: Paired t-test":
                results = self.paired_t_test()
            elif test_selected == "Equality of Means: Equal Variance t-test":
                results = self.equal_variance_t_test()
            elif test_selected == "Equality of Means: Unequal Variance t-test":
                results = self.unequal_variance_t_test()
            elif test_selected == "Equality of Variances: F-test":
                results = self.f_test()
            elif test_selected == "Equality of Variances: Levene's test":
                results = self.levenes_test()
            elif test_selected == "Equality of Variances: Bartlett’s test":
                results = self.bartletts_test()
            elif test_selected == "Normality: Kolmogorov-Smirnov test":
                results = self.kolmogorov_smirnov_test()
            elif test_selected == "Normality: Mardia’s test of multivariate normality":
                results = self.mardias_test()
            elif test_selected == "Contingency Analysis":
                results = self.contingency_analysis()
            elif test_selected == "Reference vs Predicted: Scatter Plot":
                results = self.plot_reference_vs_predicted()
        except Exception as e:
            results = f"Error running test: {e}"
            print(results)

        self.results_text.config(text=results)

    def paired_t_test(self):
        t_stat, p_value = stats.ttest_rel(self.reference_values_statistical, self.predicted_values_statistical)
        return f"Paired t-test\nT-statistic: {t_stat}\nP-value: {p_value}"

    def equal_variance_t_test(self):
        t_stat, p_value = stats.ttest_ind(self.reference_values_statistical, self.predicted_values_statistical, equal_var=True)
        return f"Equal Variance t-test\nT-statistic: {t_stat}\nP-value: {p_value}"

    def unequal_variance_t_test(self):
        t_stat, p_value = stats.ttest_ind(self.reference_values_statistical, self.predicted_values_statistical, equal_var=False)
        return f"Unequal Variance t-test\nT-statistic: {t_stat}\nP-value: {p_value}"

    def f_test(self):
        f_stat, p_value = stats.f_oneway(self.reference_values_statistical, self.predicted_values_statistical)
        return f"F-test\nF-statistic: {f_stat}\nP-value: {p_value}"

    def levenes_test(self):
        stat, p_value = stats.levene(self.reference_values_statistical, self.predicted_values_statistical)
        return f"Levene's test\nStatistic: {stat}\nP-value: {p_value}"

    def bartletts_test(self):
        stat, p_value = stats.bartlett(self.reference_values_statistical, self.predicted_values_statistical)
        return f"Bartlett's test\nStatistic: {stat}\nP-value: {p_value}"

    def kolmogorov_smirnov_test(self):
        stat, p_value = stats.kstest(self.reference_values_statistical, 'norm')
        return f"Kolmogorov-Smirnov test\nStatistic: {stat}\nP-value: {p_value}"

    def mardias_test(self):
        return "Mardia’s test of multivariate normality: Not implemented"

    def contingency_analysis(self):
        return "Contingency Analysis: Not implemented"

    def plot_reference_vs_predicted(self):
        """Plots Reference vs Predicted scatter plot with R2 and RMSE in the legend."""

        self.ax_stats.clear()

        # Calculate R2 and RMSE
        r2 = r2_score(self.reference_values_statistical, self.predicted_values_statistical)
        rmse = np.sqrt(mean_squared_error(self.reference_values_statistical, self.predicted_values_statistical))

        # Format the label to include the metrics
        stats_label = f'Data Points\n$R^2$ = {r2:.4f}\nRMSE = {rmse:.4f}'

        # Plot scatter with the new label
        self.ax_stats.scatter(
            self.reference_values_statistical, 
            self.predicted_values_statistical, 
            color='blue', 
            label=stats_label
        )

        # Calculate limits for the ideal line
        min_val = min(min(self.reference_values_statistical), min(self.predicted_values_statistical))
        max_val = max(max(self.reference_values_statistical), max(self.predicted_values_statistical))
        
        self.ax_stats.plot([min_val, max_val], [min_val, max_val], 'r--', label='Ideal Line (y=x)')

        self.ax_stats.set_xlabel('Reference Values')
        self.ax_stats.set_ylabel('Predicted Values')
        self.ax_stats.set_title('Reference vs Predicted Scatter Plot')
        
        # Display the legend
        self.ax_stats.legend()
        self.ax_stats.grid(True)
        self.ax_stats.set_aspect('equal', adjustable='box')  # Makes X and Y scale equal

        self.canvas_stats.draw()

        return "Reference vs Predicted scatter plot drawn successfully."

        #################################### END OF statistical test TAB #################################################

