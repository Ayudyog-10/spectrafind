# ui/tabs/linear_graph_tab.py
# ═══════════════════════════════════════════════════════════════
# LinearGraphTabMixin: Linear Graph tab UI and methods
# ═══════════════════════════════════════════════════════════════

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import traceback
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk


class LinearGraphTabMixin:
    """Mixin providing create_linear_graph_tab() and related methods."""

    def create_linear_graph_tab(self):

        # 🎨 Premium Web-Inspired Palette
        APP_BG = "#F8FAFC"         # Slate 50
        CARD_BG = "#FFFFFF"        # White (Left panel controls)
        GRAPH_BG = "#F1F5F9"       # Slate 100 (Darker inset for the graph)
        BORDER_COLOR = "#E2E8F0"   # Slate 200
        TEXT_MAIN = "#0F172A"      # Slate 900
        TEXT_MUTED = "#64748B"     # Slate 500
        PRIMARY = "#2563EB"        # Blue 600

        # 🛠 Main Frame (30/70 Split Layout)
        main_frame = tk.Frame(self.linear_graph_tab, bg=APP_BG)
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

        def flat_button(parent, text, command, bg_color):
            btn = tk.Button(
                parent, text=text, command=command, bg=bg_color, fg="white", 
                font=("Segoe UI", 10, "bold"), relief="flat", bd=0, padx=10, pady=8, cursor="hand2"
            )
            btn.bind("<Enter>", lambda e: btn.config(bg="#1E293B")) # Hover effect
            btn.bind("<Leave>", lambda e: btn.config(bg=bg_color))
            return btn

        # --- Card 1: Graph Configuration ---
        config_card, config_body = create_card(left_panel, "⚙️ Graph Configuration")
        config_card.pack(fill=tk.X, pady=(0, 15))

        for i in range(2): config_body.columnconfigure(i, weight=1)

        # Wavelength Entry
        tk.Label(config_body, text="Target Wavelength (nm):", bg=CARD_BG, fg=TEXT_MAIN, font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=2, pady=(0, 5), sticky="w")
        self.wavelength_entry = tk.IntVar(value=0)
        ttk.Entry(config_body, textvariable=self.wavelength_entry, font=("Segoe UI", 11)).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 15), ipady=4)

        # Plot Style Dropdown
        tk.Label(config_body, text="Select Plot Style:", bg=CARD_BG, fg=TEXT_MAIN, font=("Segoe UI", 10, "bold")).grid(row=2, column=0, columnspan=2, pady=(0, 5), sticky="w")
        self.plot_style = ttk.Combobox(config_body, values=["Dot", "Line", "Dot+Line"], state="readonly", font=("Segoe UI", 10))
        self.plot_style.set("Dot+Line")
        self.plot_style.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 20), ipady=4)

        # Plot Button
        flat_button(config_body, "📈 Generate Linear Plot", self.linear_plot, PRIMARY).grid(row=4, column=0, columnspan=2, sticky="ew")

        # =====================================================
        # 📈 RIGHT PANEL (Graphical Output)
        # =====================================================
        right_panel = tk.Frame(main_frame, bg=APP_BG)
        right_panel.grid(row=0, column=1, sticky="nswe", padx=(10, 0))

        title_lbl = tk.Label(right_panel, text="Linear Correlation Graph", bg=APP_BG, fg=TEXT_MAIN, font=("Segoe UI", 18, "bold"))
        title_lbl.pack(anchor="w", pady=(0, 15))

        # --- Plot Card ---
        self.plot_canvas_linear_graph = tk.Frame(right_panel, bg=GRAPH_BG, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=10, pady=10)
        self.plot_canvas_linear_graph.pack(fill=tk.BOTH, expand=True)

        self.fig_linear_graph = Figure(figsize=(8, 10), dpi=100)
        self.fig_linear_graph.patch.set_facecolor(GRAPH_BG)

        self.ax_linear_graph = self.fig_linear_graph.add_subplot(111)
        self.ax_linear_graph.set_facecolor(GRAPH_BG)
        self.ax_linear_graph.set_title("Reference vs Absorbance", fontsize=12, fontweight="bold", color=TEXT_MAIN)
        self.ax_linear_graph.set_xlabel("Reference Value", fontsize=10, fontweight="bold", color=TEXT_MUTED)
        self.ax_linear_graph.set_ylabel("Absorbance at Target Wavelength", fontsize=10, fontweight="bold", color=TEXT_MUTED)

        # Clean axes & White Gridlines
        self.ax_linear_graph.spines["bottom"].set_color(BORDER_COLOR)
        self.ax_linear_graph.spines["left"].set_color(BORDER_COLOR)
        self.ax_linear_graph.spines["top"].set_visible(False)
        self.ax_linear_graph.spines["right"].set_visible(False)
        self.ax_linear_graph.grid(True, linestyle="-", color="#FFFFFF", linewidth=1.5)

        # Toolbar Container
        self.toolbar_frame_linear_graph = tk.Frame(self.plot_canvas_linear_graph, bg=GRAPH_BG)
        self.toolbar_frame_linear_graph.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))

        # Canvas
        self.canvas_linear_graph = FigureCanvasTkAgg(self.fig_linear_graph, master=self.plot_canvas_linear_graph)
        self.canvas_linear_graph.draw()
        self.canvas_linear_graph.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Toolbar
        self.toolbar_linear_graph = NavigationToolbar2Tk(self.canvas_linear_graph, self.toolbar_frame_linear_graph)
        self.toolbar_linear_graph.update()
        self.toolbar_linear_graph.config(background=GRAPH_BG)
        for button in self.toolbar_linear_graph.winfo_children():
            button.config(background=GRAPH_BG)

        # Tooltip Container (initialized in linear_plot)
        self.hover_lines = []

    def linear_plot(self):

        if getattr(self, 'data', None) is None:
            messagebox.showerror("Error", "Load data first.")
            return

        try:
            wavelength_val = float(self.wavelength_entry.get())
        except ValueError:
            messagebox.showerror("Invalid Input", "Please enter a valid numeric value for wavelength.")
            return

        # Find closest wavelength index
        closest_idx = (np.abs(self.wavelengths - wavelength_val)).argmin()
        
        try:
            # We use closest_idx directly since input_data is pure spectra (no reference columns inside it)
            y = self.input_data[:, closest_idx] 
        except IndexError:
            messagebox.showerror("Data Error", "Wavelength index out of bounds. Please check your data structure.")
            return

        # Format Reference Data (Handle both 1D and 2D multi-target scenarios)
        x_full = self.reference_values
        if x_full.ndim == 1:
            x_full = x_full.reshape(-1, 1)

        num_targets = x_full.shape[1]

        # Plot style
        style = self.plot_style.get()
        if style == "Dot":
            line_style, marker_style = '', 'o'
        elif style == "Line":
            line_style, marker_style = '-', ''
        else:  # Dot+Line
            line_style, marker_style = '-', 'o'

        # Clear previous plot & tooltip data
        self.ax_linear_graph.clear()
        self.hover_lines = []

        # Color palette for multiple targets
        colors = ['#2563EB', '#16A34A', '#EF4444', '#F59E0B', '#8B5CF6', '#14B8A6']

        # Loop through each target and plot it
        for i in range(num_targets):
            x = x_full[:, i]
            
            # Clean NaNs for this specific target
            mask = ~np.isnan(x) & ~np.isnan(y)
            x_clean = x[mask]
            y_clean = y[mask]

            if len(x_clean) == 0:
                continue # Skip if no valid data

            target_label = f"Target {i+1}" if num_targets > 1 else "Reference"
            color = colors[i % len(colors)]

            # Plot Data
            line, = self.ax_linear_graph.plot(
                x_clean, y_clean,
                linestyle=line_style,
                marker=marker_style,
                color=color,
                alpha=0.7,
                label=f"{target_label} (WL: {self.wavelengths[closest_idx]:.2f} nm)"
            )
            
            # Save line data for tooltips
            self.hover_lines.append((line, x_clean, y_clean, target_label))

        # Reset Labels & Styling after clear()
        self.ax_linear_graph.set_title("Reference vs Absorbance", fontsize=12, fontweight="bold", color="#0F172A")
        self.ax_linear_graph.set_xlabel("Reference Value", fontsize=10, fontweight="bold", color="#64748B")
        self.ax_linear_graph.set_ylabel(f"Absorbance at {self.wavelengths[closest_idx]:.2f} nm", fontsize=10, fontweight="bold", color="#64748B")
        self.ax_linear_graph.grid(True, linestyle="-", color="#FFFFFF", linewidth=1.5)
        self.ax_linear_graph.legend()

        # =====================================================
        # TOOLTIP (HOVER) LOGIC FOR MULTI-LINE
        # =====================================================
        annot = self.ax_linear_graph.annotate(
            "", xy=(0, 0), xytext=(15, 15), textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.4", fc="#1E293B", ec="#E2E8F0", alpha=0.9),
            arrowprops=dict(arrowstyle="->", color="#1E293B"),
            color="white", fontfamily="sans-serif", fontsize=9
        )
        annot.set_visible(False)

        def update_annot(ind, line, x_data, y_data, t_label):
            idx = ind["ind"][0]
            annot.xy = (x_data[idx], y_data[idx])
            text = f"[{t_label}]\nRef: {x_data[idx]:.3f}\nAbs: {y_data[idx]:.3f}"
            annot.set_text(text)

        def hover(event):
            vis = annot.get_visible()
            if event.inaxes == self.ax_linear_graph:
                for line, x_data, y_data, t_label in self.hover_lines:
                    cont, ind = line.contains(event)
                    if cont:
                        update_annot(ind, line, x_data, y_data, t_label)
                        annot.set_visible(True)
                        self.fig_linear_graph.canvas.draw_idle()
                        return
                if vis:
                    annot.set_visible(False)
                    self.fig_linear_graph.canvas.draw_idle()

        # Connect the hover event
        self.fig_linear_graph.canvas.mpl_connect("motion_notify_event", hover)

        # Refresh the canvas
        self.canvas_linear_graph.draw()

        ################################################## end of linear_graph tab ####################################################

