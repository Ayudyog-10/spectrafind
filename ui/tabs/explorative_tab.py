# ui/tabs/explorative_tab.py
# ═══════════════════════════════════════════════════════════════
# ExplorativeTabMixin: Explorative Methods tab UI and methods
# (PCA, MCR, Factor Analysis, etc.)
# ═══════════════════════════════════════════════════════════════

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import traceback
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA, NMF
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import FactorAnalysis
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from mpl_toolkits.mplot3d import Axes3D


class ExplorativeTabMixin:
    """Mixin providing create_Explorative_Methods_tab() and related methods."""

    def create_Explorative_Methods_tab(self):

        # 🎨 Premium Web-Inspired Palette
        APP_BG = "#F8FAFC"         # Slate 50
        CARD_BG = "#FFFFFF"        # White (Left panel controls)
        GRAPH_BG = "#F1F5F9"       # Slate 100 (Darker inset for the graph)
        BORDER_COLOR = "#E2E8F0"   # Slate 200
        TEXT_MAIN = "#0F172A"      # Slate 900
        TEXT_MUTED = "#64748B"     # Slate 500
        PRIMARY = "#2563EB"        # Blue 600

        # 🛠 Main Frame (30/70 Split Layout)
        main_frame = tk.Frame(self.tab_Explorative_Methods, bg=APP_BG)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(0, weight=2, uniform="main_split") # 40% Left (room for the controls beside the sidebar)
        main_frame.grid_columnconfigure(1, weight=3, uniform="main_split") # 60% Right

        # =====================================================
        # 🎛️ LEFT PANEL (Controls)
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

        # --- Card 1: Method Configuration ---
        config_card, self.control_frame = create_card(left_panel, "⚙️ Analysis Setup")
        config_card.pack(fill=tk.X, pady=(0, 15))

        # Dropdown for Method Selection
        tk.Label(self.control_frame, text="Select Algorithm:", bg=CARD_BG, fg=TEXT_MAIN, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 5))
        self.method_var = tk.StringVar(value="PCA")
        self.method_dropdown = ttk.Combobox(self.control_frame, textvariable=self.method_var, values=["PCA", "MCR"], state="readonly", font=("Segoe UI", 10))
        self.method_dropdown.pack(fill=tk.X, pady=(0, 15), ipady=4)
        self.method_dropdown.bind("<<ComboboxSelected>>", self.update_dynamic_buttons)

        # Components Entry
        tk.Label(self.control_frame, text="Target Components:", bg=CARD_BG, fg=TEXT_MAIN, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 5))
        self.n_components_explorative = ttk.Entry(self.control_frame, font=("Segoe UI", 11))
        self.n_components_explorative.pack(fill=tk.X, pady=(0, 15), ipady=4)
        self.n_components_explorative.insert(0, "2") # Default value

        # --- Card 2: Dynamic Execution ---
        exec_card, self.dynamic_button_frame = create_card(left_panel, "⚡ Execution")
        exec_card.pack(fill=tk.X)

        # =====================================================
        # 📈 RIGHT PANEL (Graphical Output)
        # =====================================================
        right_panel = tk.Frame(main_frame, bg=APP_BG)
        right_panel.grid(row=0, column=1, sticky="nswe", padx=(10, 0))

        title_lbl = tk.Label(right_panel, text="🔍 Explorative Methods", bg=APP_BG, fg=TEXT_MAIN, font=("Segoe UI", 18, "bold"))
        title_lbl.pack(anchor="w", pady=(0, 15))

        # --- Plot Card ---
        self.plot_frame = tk.Frame(right_panel, bg=GRAPH_BG, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=10, pady=10)
        self.plot_frame.pack(fill=tk.BOTH, expand=True)

        self.figure = Figure(figsize=(6, 5), dpi=100)
        self.figure.patch.set_facecolor(GRAPH_BG)

        self.ax_explorative = self.figure.add_subplot(111) 
        self.ax_explorative.set_facecolor(GRAPH_BG)

        # Clean axes & White Gridlines
        self.ax_explorative.spines["bottom"].set_color(BORDER_COLOR)
        self.ax_explorative.spines["left"].set_color(BORDER_COLOR)
        self.ax_explorative.spines["top"].set_visible(False)
        self.ax_explorative.spines["right"].set_visible(False)
        self.ax_explorative.grid(True, linestyle="-", color="#FFFFFF", linewidth=1.5)

        # Toolbar Container
        self.toolbar_frame = tk.Frame(self.plot_frame, bg=GRAPH_BG)
        self.toolbar_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))

        # Canvas
        self.canvas_explorative = FigureCanvasTkAgg(self.figure, master=self.plot_frame)
        self.canvas_explorative.draw()
        self.canvas_explorative.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Toolbar
        self.toolbar = NavigationToolbar2Tk(self.canvas_explorative, self.toolbar_frame)
        self.toolbar.update()
        self.toolbar.config(background=GRAPH_BG)
        for button in self.toolbar.winfo_children():
            button.config(background=GRAPH_BG)

        # Initialize the buttons for the default state (PCA)
        self.update_dynamic_buttons()

    def update_dynamic_buttons(self, event=None):
        """Clears the dynamic frame and populates it based on the selected method."""

        CARD_BG = "#FFFFFF"
        TEXT_MAIN = "#0F172A"
        TEXT_MUTED = "#64748B"
        PRIMARY = "#2563EB"

        def flat_button(parent, text, command, bg_color):
            btn = tk.Button(
                parent, text=text, command=command, bg=bg_color, fg="white", 
                font=("Segoe UI", 10, "bold"), relief="flat", bd=0, padx=10, pady=8, cursor="hand2"
            )
            btn.bind("<Enter>", lambda e: btn.config(bg="#1E293B")) # Hover effect
            btn.bind("<Leave>", lambda e: btn.config(bg=bg_color))
            return btn

        # Clear existing buttons
        for widget in self.dynamic_button_frame.winfo_children():
            widget.destroy()

        selected_method = self.method_var.get()

        if selected_method == "PCA":
            # 1. PC Dropdowns for Scatter Plot
            pc_frame = tk.Frame(self.dynamic_button_frame, bg=CARD_BG)
            pc_frame.pack(fill=tk.X, pady=(0, 15))
            
            for i in range(2): pc_frame.columnconfigure(i, weight=1)
            
            tk.Label(pc_frame, text="X-Axis:", bg=CARD_BG, fg=TEXT_MUTED, font=("Segoe UI", 9, "bold")).grid(row=0, column=0, pady=(0,5), sticky="w")
            self.pc_x_var = tk.StringVar(value="PC1")
            self.pc_x_combo = ttk.Combobox(pc_frame, textvariable=self.pc_x_var, state="readonly", font=("Segoe UI", 9))
            self.pc_x_combo.grid(row=1, column=0, sticky="ew", padx=(0,5))
            
            tk.Label(pc_frame, text="Y-Axis:", bg=CARD_BG, fg=TEXT_MUTED, font=("Segoe UI", 9, "bold")).grid(row=0, column=1, pady=(0,5), sticky="w")
            self.pc_y_var = tk.StringVar(value="PC2")
            self.pc_y_combo = ttk.Combobox(pc_frame, textvariable=self.pc_y_var, state="readonly", font=("Segoe UI", 9))
            self.pc_y_combo.grid(row=1, column=1, sticky="ew", padx=(5,0))

            # 2. PCA Buttons
            flat_button(self.dynamic_button_frame, "📊 PCA Variance", self.pca_variance, TEXT_MAIN).pack(fill=tk.X, pady=(0, 8))
            flat_button(self.dynamic_button_frame, "🔄 PCA Scatter", self.pca_scatter, PRIMARY).pack(fill=tk.X, pady=(0, 8))
            flat_button(self.dynamic_button_frame, "📈 2D Loading", self.show_2d_loadings, TEXT_MUTED).pack(fill=tk.X, pady=(0, 8))
            flat_button(self.dynamic_button_frame, "🧊 3D Loading", self.show_3d_loadings, TEXT_MUTED).pack(fill=tk.X)

        elif selected_method == "MCR":
            # MCR Buttons
            flat_button(self.dynamic_button_frame, "📈 Run MCR", self.run_mcr_gui, PRIMARY).pack(fill=tk.X)

# ==========================================
    # 2. PCA METHODS
    # ==========================================
    def pca_variance(self):
        """Calculates PCA Variance, plots it, and prompts to save the PCA transformed data."""

        try:
            try:
                n_components = int(self.n_components_explorative.get())
            except ValueError:
                messagebox.showerror("Error", "Number of components must be an integer.")
                return

            max_components = min(self.input_data.shape[0], self.input_data.shape[1])
            if n_components < 1 or n_components > max_components:
                messagebox.showerror("Error", f"Number of components must be between 1 and {max_components}.")
                return

            X = self.input_data
            y = getattr(self, 'reference_values', None)

            # === Load Wavelengths for Data Export ===
            try:
                df_wave = pd.read_csv("wavelength_real.csv") if "csv" in "wavelength_real.xlsx" else pd.read_excel("wavelength_real.xlsx") # fallback
                wavelengths = df_wave["Wavelength"].values
                if X.shape[1] > len(wavelengths):
                    raise ValueError("Input data has more columns than available wavelengths.")
                used_wavelengths = wavelengths[:X.shape[1]]
            except Exception:
                used_wavelengths = [f"Var{i+1}" for i in range(X.shape[1])]

            # === Fit PCA ===
            pca = PCA(n_components=n_components)
            X_pca = pca.fit_transform(X)
            
            self._pca_model = pca
            self._pca_used_wavelengths = used_wavelengths

            # === Plot Variance ===
            variance_ratio = pca.explained_variance_ratio_
            self.plot_explained_variance(variance_ratio)

            messagebox.showinfo("Success", f"PCA Variance Calculated.\n\nComponents: {n_components}")

        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

    def plot_explained_variance(self, variance_ratio):
        try:
            self.ax_explorative.clear()
            cumulative_variance = variance_ratio.cumsum()
            
            # FIX: Updated to plt.get_cmap to avoid deprecation warnings
            cmap = plt.get_cmap("tab10")
            bar_colors = [cmap(i % 10) for i in range(len(variance_ratio))]
            
            bars = self.ax_explorative.bar(
                range(1, len(variance_ratio) + 1), 
                variance_ratio * 100, 
                alpha=0.8, color=bar_colors, edgecolor="black"
            )
            
            self.ax_explorative.plot(
                range(1, len(cumulative_variance) + 1), cumulative_variance * 100, 
                marker='o', color='red', linestyle='-', linewidth=2, label="Cumulative Explained Variance"
            )
            
            for i, (var, cum_var) in enumerate(zip(variance_ratio, cumulative_variance)):
                self.ax_explorative.text(i + 1, var * 100 + 1, f"{var * 100:.1f}%", ha='center', fontsize=10)
                self.ax_explorative.text(i + 1, cum_var * 100 + 1, f"{cum_var * 100:.1f}%", ha='center', fontsize=10, color='red')
            
            self.ax_explorative.set_xlabel("Principal Components")
            self.ax_explorative.set_ylabel("Explained Variance (%)")
            self.ax_explorative.set_title("Explained Variance by Principal Component")
            self.ax_explorative.legend(loc="upper left")
            self.ax_explorative.grid(True, linestyle='--', alpha=0.5)
            self.canvas_explorative.draw()
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

    def pca_scatter(self):
        """Plots the PCA Scatter where EVERY CLASS has its own color, with a responsive legend."""

        try:
            y_raw = self.reference_values
            X = self.input_data
            n_components = int(self.n_components_explorative.get())

            # --- FIX 2: Safely flatten 2D references into composite strings for coloring ---
            y_str = np.array(y_raw).astype(str)
            if y_str.ndim > 1 and y_str.shape[1] > 1:
                y = np.array([" | ".join(row) for row in y_str])
            else:
                y = y_str.flatten()

            # === Fit PCA ===
            pca = PCA(n_components=n_components)
            X_pca = pca.fit_transform(X)

            # === Update dropdowns ===
            pc_options = [f"PC{i+1}" for i in range(n_components)]
            self.pc_x_combo['values'] = pc_options
            self.pc_y_combo['values'] = pc_options

            current_pc_x = self.pc_x_var.get()
            current_pc_y = self.pc_y_var.get()
            if not current_pc_x or current_pc_x not in pc_options:
                current_pc_x = "PC1"
            if not current_pc_y or current_pc_y not in pc_options:
                current_pc_y = "PC2"

            self.pc_x_var.set(current_pc_x)
            self.pc_y_var.set(current_pc_y)

            pc_x = int(current_pc_x.replace("PC", "")) - 1
            pc_y = int(current_pc_y.replace("PC", "")) - 1
            if pc_x >= n_components or pc_y >= n_components:
                messagebox.showwarning("Invalid PC", "Selected PCs exceed available components.")
                return

            # === Plot 2D PCA Scatter ===
            self.ax_explorative.clear()
            
            unique_classes = np.unique(y)
            num_classes = len(unique_classes)
            
            # Warn the user if they are trying to plot continuous variables instead of categories
            if num_classes > 50:
                messagebox.showinfo("Note", "Your reference values appear to be continuous numbers rather than categories. The plot will generate many unique colors.")
            
            if num_classes <= 10:
                cmap = plt.get_cmap("tab10")
                colors = [cmap(i) for i in range(num_classes)]
            elif num_classes <= 20:
                cmap = plt.get_cmap("tab20")
                colors = [cmap(i) for i in range(num_classes)]
            else:
                cmap = plt.get_cmap("nipy_spectral")
                colors = [cmap(i / max(1, (num_classes - 1))) for i in range(num_classes)]

            for i, label in enumerate(unique_classes):
                indices = np.where(y == label)
                self.ax_explorative.scatter(
                    X_pca[indices, pc_x], 
                    X_pca[indices, pc_y], 
                    color=colors[i],
                    label=f"Class {label}",
                    edgecolors='black',
                    s=60,
                    alpha=0.8
                )

            self.ax_explorative.set_xlabel(current_pc_x, fontweight="bold")
            self.ax_explorative.set_ylabel(current_pc_y, fontweight="bold")
            self.ax_explorative.set_title(f"PCA - {current_pc_x} vs {current_pc_y}", fontweight="bold")
            
            # --- Dynamic Legend Columns ---
            num_cols = 1
            if num_classes > 40:
                num_cols = 4
            elif num_classes > 20:
                num_cols = 3
            elif num_classes > 10:
                num_cols = 2

            # Place legend outside to the right, using the calculated number of columns
            legend = self.ax_explorative.legend(
                loc='center left', 
                bbox_to_anchor=(1.02, 0.5), 
                fontsize=8,
                ncol=num_cols
            )
            legend.set_draggable(True)
            
            self.ax_explorative.grid(True, linestyle="--", alpha=0.5)
            
            # Adjust layout manually so the plot takes up maximum space and isn't squished by tight_layout
            self.figure.subplots_adjust(left=0.1, right=0.75, top=0.9, bottom=0.1)
            self.canvas_explorative.draw()

            # === Right-click Info ===
            def on_right_click(event):
                mouse_x, mouse_y = event.xdata, event.ydata
                if mouse_x is None or mouse_y is None: 
                    return
                distances = np.sqrt((X_pca[:, pc_x] - mouse_x) ** 2 + (X_pca[:, pc_y] - mouse_y) ** 2)
                closest_point_idx = np.argmin(distances)
                class_label = y[closest_point_idx]
                messagebox.showinfo("Point Information", f"Point belongs to Class: {class_label}")

            self.ax_explorative.figure.canvas.mpl_connect('button_press_event', on_right_click)

        except Exception as e:
            messagebox.showerror("Error", f"An error occurred during PCA Scatter plotting:\n{e}")

    # ==========================================
    # 3. PCA LOADINGS METHODS
    # ==========================================
    def show_2d_loadings(self):
        try:
            if not hasattr(self, "_pca_model") or not hasattr(self, "_pca_used_wavelengths"):
                messagebox.showwarning("Not Available", "Please run PCA Variance first.")
                return

            pca = self._pca_model
            used_wavelengths = self._pca_used_wavelengths
            loadings = pca.components_.T

            fig = plt.figure(figsize=(10, 8))
            ax = fig.add_subplot(111) 
            
            # FIX: Updated to plt.get_cmap
            cmap = plt.get_cmap("tab20")
            colors = [cmap(i % 20) for i in range(len(used_wavelengths))]

            for i, (x, y) in enumerate(loadings[:, :2]):
                ax.arrow(0, 0, x, y, color=colors[i], alpha=0.6, head_width=0.015, head_length=0.015, length_includes_head=True)
                label = str(used_wavelengths[i]) if isinstance(used_wavelengths[i], (int, float)) else f"Var{i+1}"
                ax.text(x * 1.05, y * 1.05, label, fontsize=8, color=colors[i])

            ax.set_xlabel("PC1")
            ax.set_ylabel("PC2")
            ax.set_title("2D PCA Loadings")
            ax.grid(True)
            ax.axhline(0, color='black', linewidth=0.8, linestyle='--')
            ax.axvline(0, color='black', linewidth=0.8, linestyle='--')

            max_val = max(abs(loadings[:, 0]).max(), abs(loadings[:, 1]).max()) * 1.2
            ax.set_xlim(-max_val, max_val)
            ax.set_ylim(-max_val, max_val)

            fig.tight_layout()
            fig.show()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to show 2D Loadings:\n{e}")

    def show_3d_loadings(self):
        try:
            if not hasattr(self, "_pca_model") or not hasattr(self, "_pca_used_wavelengths"):
                messagebox.showwarning("Not Available", "Please run PCA Variance first.")
                return

            pca = self._pca_model
            used_wavelengths = self._pca_used_wavelengths
            loadings = pca.components_.T

            fig = plt.figure(figsize=(12, 8))
            ax = fig.add_subplot(111, projection='3d')
            
            # FIX: Updated to plt.get_cmap
            cmap = plt.get_cmap("tab20")
            colors = [cmap(i % 20) for i in range(len(used_wavelengths))]

            for i, (x, y, z) in enumerate(loadings[:, :3]):
                ax.quiver(0, 0, 0, x, y, z, color=colors[i], alpha=0.6)
                label = str(used_wavelengths[i]) if isinstance(used_wavelengths[i], (int, float)) else f"Var{i+1}"
                ax.text(x, y, z, label, fontsize=8, color=colors[i])

            ax.set_xlabel("PC1")
            ax.set_ylabel("PC2")
            ax.set_zlabel("PC3")
            ax.set_title("3D PCA Loadings")
            ax.grid(True)
            fig.tight_layout()
            fig.show()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to show 3D Loadings:\n{e}")

    # ==========================================
    # 4. MCR METHODS
    # ==========================================
    def run_mcr_gui(self):
        try:
            n_components = int(self.n_components_explorative.get())
            conc, spec = self.perform_mcr(self.input_data, n_components=n_components)
            
            if conc is not None and spec is not None:
                self.ax_explorative.clear()
                for i in range(spec.shape[0]):
                    self.ax_explorative.plot(spec.iloc[i, :], label=f"Component {i+1}")
                self.ax_explorative.set_title("MCR Spectral Profiles")
                self.ax_explorative.set_xlabel("Variables / Wavelengths")
                self.ax_explorative.set_ylabel("Intensity")
                self.ax_explorative.legend()
                self.canvas_explorative.draw()
                messagebox.showinfo("SUCCESS", "MCR executed and plotted successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to run MCR:\n{e}")

    def perform_mcr(self, data, n_components=2, max_iter=100, tol=1e-4):
        try:
            nmf = NMF(n_components=n_components, max_iter=max_iter, tol=tol, init='random', random_state=0)
            concentration_profiles = nmf.fit_transform(data)
            spectral_profiles = nmf.components_
            return pd.DataFrame(concentration_profiles), pd.DataFrame(spectral_profiles)
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")
            return None, None

    ##########################################################################################################3

    def display_output(self, text):
        try:
            self.output_text.delete(1.0, tk.END)
            self.output_text.insert(tk.END, text)
            self.output_text.tag_config("info", foreground="lime")
            self.output_text.tag_config("error", foreground="red")
            self.output_text.tag_config("warning", foreground="yellow")

            if "error" in text.lower():
                self.output_text.insert(tk.END, text, "error")
            elif "warning" in text.lower():
                self.output_text.insert(tk.END, text, "warning")
            else:
                self.output_text.insert(tk.END, text, "info")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")
    
    # Function to perform PCA
    def run_pca(self):
        try:
            n_components = int(self.n_components_entry.get())
            data = self.preprocess_data(self.input_data)
            
            components, variance = self.perform_pca(data, n_components)
            output = f"PCA Components:\n{components}\n\nExplained Variance:\n{variance}"
            self.display_output(output)
            
            # Save the PCA components
            self.save_data(components, "PCA Components")
            
        except Exception as e:
            self.display_output(f"Error in PCA: {e}")

    # Function to perform Rotated PCA
    def run_rotated_pca(self):
        try:
            n_components = int(self.n_components_entry.get())
            rotation = getattr(self, "rotation_type", None).get() if hasattr(self, "rotation_type") else "varimax"
            data = self.preprocess_data(self.input_data)
            
            rotated_components = self.perform_rotated_pca(data, n_components, rotation)
            output = f"Rotated PCA Components:\n{rotated_components}"
            self.display_output(output)
            
            # Save the Rotated PCA components
            self.save_data(rotated_components, "Rotated PCA Components")
            
        except Exception as e:
            self.display_output(f"Error in Rotated PCA: {e}")

    # Function to perform MCR
    def run_mcr(self):
        try:
            n_components = int(self.n_components_entry.get())
            data = self.preprocess_data(self.input_data)
            
            # Shift data if it contains negative values
            if np.min(data) < 0:
                data = data - np.min(data)

            concentration, spectra = self.perform_mcr(data, n_components)
            output = f"MCR Concentration Profiles:\n{concentration}\n\nMCR Spectra Profiles:\n{spectra}"
            self.display_output(output)
            
            # Save the MCR concentration profiles
            self.save_data(concentration, "MCR Concentration Profiles")
            # Save the MCR spectra profiles
            self.save_data(spectra, "MCR Spectra Profiles")
            
        except Exception as e:
            self.display_output(f"Error in MCR: {e}")

    # Data Processing Functions
    def perform_pca(self, data, n_components=2):
        try:
            pca = PCA(n_components=n_components)
            pca_components = pca.fit_transform(data)
            explained_variance = pca.explained_variance_ratio_
            return pd.DataFrame(pca_components), explained_variance
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")
            return None, None

    def perform_rotated_pca(self, data, n_components=2, rotation="varimax"):
        try:
            # scikit-learn (BSD) factor analysis; rotation: "varimax" or "quartimax"
            fa = FactorAnalysis(n_components=n_components, rotation=rotation if rotation in ("varimax", "quartimax") else "varimax")
            fa.fit(data)
            rotated_components = fa.transform(data)
            return pd.DataFrame(rotated_components)
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")
            return None

    # Preprocessing for Scaling and Validation
    def preprocess_data(self, data):
        try:
            scaler = StandardScaler()
            return scaler.fit_transform(data)
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")
            return None
        #################################### END OF EXPLORATIVE METHOD TAB #################################################

####################################### cluster_analysis_ TAB ######################################################


