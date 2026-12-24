# ui/tabs/cluster_tab.py
# ═══════════════════════════════════════════════════════════════
# ClusterTabMixin: Cluster Analysis tab UI and methods
# (K-Means, HCA, Dendrogram)
# ═══════════════════════════════════════════════════════════════

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import traceback
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.decomposition import PCA
from scipy.cluster.hierarchy import dendrogram, linkage
import matplotlib.pyplot as plt
import matplotlib.cm as cm
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk


class ClusterTabMixin:
    """Mixin providing create_cluster_analysis_tab() and related methods."""

    def create_cluster_analysis_tab(self):
        TEXT_COLOR = "#333"        
        # Main frame for cluster analysis (expands with window)
        main_frame = tk.Frame(self.cluster_analysis_tab, bg="#ecf0f1", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(0, weight=4, minsize=420)
        main_frame.grid_columnconfigure(1, weight=6)

        # Left frame (Clustering Methods)
        methods_frame = tk.Frame(main_frame, padx=15, pady=15, bg="#bdc3c7", relief="ridge", bd=5)
        methods_frame.grid(row=0, column=0, sticky='nswe')
        for i in range(6):
            methods_frame.columnconfigure(i, weight=1)  
            methods_frame.rowconfigure(i, weight=1)  
            
        # Title Label
        header_label = ttk.Label(methods_frame, text="Cluster Analysis", font=("Arial", 14, "bold"), background="#bdc3c7")
        header_label.grid(row=0, column=0, columnspan=2, pady=(0, 10))

        # K-means Clustering
        kmeans_frame = ttk.Labelframe(methods_frame, text="K-means Clustering", padding=(20,15))
        kmeans_frame.grid(row=1, column=0, sticky="w", pady=(10, 10))

        for i in range(6):
            kmeans_frame.columnconfigure(i, weight=1)  
            kmeans_frame.rowconfigure(i, weight=1) 

        ttk.Label(kmeans_frame, text="Number of Clusters:").grid(row=0, column=0, sticky="w")
        self.kmeans_clusters = tk.IntVar(value=3)
        ttk.Entry(kmeans_frame, textvariable=self.kmeans_clusters, width=5).grid(row=0, column=1, sticky="w")
        kmeans_button = ttk.Button(kmeans_frame, text="Run K-means", command=self.run_kmeans, style="Custom.TButton")
        kmeans_button.grid(row=1, column=0, columnspan=2, pady=5)

        # Hierarchical Clustering
        hca_frame = ttk.Labelframe(methods_frame, text="Hierarchical Cluster Analysis (HCA)", padding=(20,15))
        hca_frame.grid(row=2, column=0, sticky="w", pady=(10, 10))

        for i in range(6):
            hca_frame.columnconfigure(i, weight=1)  
            hca_frame.rowconfigure(i, weight=1)

        ttk.Label(hca_frame, text="Select Method:").grid(row=0, column=0, sticky="w")
        self.hca_method = tk.StringVar(value="Ward's Method")
        hca_methods = ["Single Linkage", "Complete Linkage", "Average Linkage", "Ward's Method"]
        ttk.OptionMenu(hca_frame, self.hca_method, *hca_methods).grid(row=0, column=1, sticky="w")
        
        ttk.Label(hca_frame, text="Number of Clusters:").grid(row=1, column=0, sticky="w")
        self.hca_clusters = tk.IntVar(value=3)
        ttk.Entry(hca_frame, textvariable=self.hca_clusters, width=5).grid(row=1, column=1, sticky="w")
        
        hca_button = ttk.Button(hca_frame, text="Run HCA", command=self.run_hca, style="Custom.TButton")
        hca_button.grid(row=2, column=0, columnspan=2, pady=5)
        
        # --- NEW: Dendrogram Button ---
        dendrogram_button = ttk.Button(hca_frame, text="🌳 Show Dendrogram", command=self.show_dendrogram, style="Custom.TButton")
        dendrogram_button.grid(row=3, column=0, columnspan=2, pady=5)

# =====================================================
        # 📉 RIGHT SIDE — PLOT AREA (MASTERCLASS DESIGN)
        # =====================================================
        
        # 🎨 Modern UI Palette mapping for the plot
        GRAPH_BG = "#F1F5F9"       # Slate 100 (Darker inset for the graph)
        BORDER_COLOR = "#E2E8F0"   # Slate 200
        TEXT_MAIN = "#0F172A"      # Slate 900
        TEXT_MUTED = "#64748B"     # Slate 500

        # 📊 Frame for the plot (right panel) - Removed RIDGE, added flat 1px border
        plot_frame = tk.Frame(main_frame, bg=GRAPH_BG, highlightbackground=BORDER_COLOR, highlightthickness=1)
        plot_frame.grid(row=0, column=1, sticky="nswe", padx=(10, 0)) # Added padding for breathing room

        # 🎨 Plot Canvas with a Modern Look - Removed RIDGE, matching background
        self.plot_canvas_cluster = tk.Frame(plot_frame, bg=GRAPH_BG, padx=10, pady=10)
        self.plot_canvas_cluster.pack(fill=tk.BOTH, expand=True)

        # 📊 Matplotlib Figure and Axes
        self.fig_cluster, self.ax_cluster = plt.subplots(figsize=(8, 10), dpi=100)
        self.fig_cluster.patch.set_facecolor(GRAPH_BG) # Match modern background

        self.ax_cluster.set_facecolor(GRAPH_BG) # Make plot area match
        self.ax_cluster.set_xlabel("Feature 1", fontsize=10, fontweight="bold", color=TEXT_MUTED)
        self.ax_cluster.set_ylabel("Feature 2", fontsize=10, fontweight="bold", color=TEXT_MUTED)

        # Clean up axes & add Premium White Gridlines
        self.ax_cluster.spines["bottom"].set_color(BORDER_COLOR)
        self.ax_cluster.spines["left"].set_color(BORDER_COLOR)
        self.ax_cluster.spines["top"].set_visible(False)
        self.ax_cluster.spines["right"].set_visible(False)
        
        # White grid lines on a light gray background look very sharp!
        self.ax_cluster.grid(True, linestyle="-", color="#FFFFFF", linewidth=1.5)

        # 🛠 Toolbar Frame - Placed at bottom, matching background
        self.toolbar_frame_cluster = tk.Frame(self.plot_canvas_cluster, bg=GRAPH_BG)
        self.toolbar_frame_cluster.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))

        # 🎨 Embed Matplotlib Canvas - Placed at TOP
        self.canvas_cluster = FigureCanvasTkAgg(self.fig_cluster, master=self.plot_canvas_cluster)
        self.canvas_cluster.draw()
        self.canvas_cluster.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.toolbar_cluster = NavigationToolbar2Tk(self.canvas_cluster, self.toolbar_frame_cluster)
        self.toolbar_cluster.update()
        
        # Override toolbar background to match the darker frame
        self.toolbar_cluster.config(background=GRAPH_BG)
        for button in self.toolbar_cluster.winfo_children():
            button.config(background=GRAPH_BG)

    def plot_clusters(self, plot_data, labels, title, xlabel="Feature 1", ylabel="Feature 2"):
        try:
            self.ax_cluster.clear()
            unique_labels = np.unique(labels)
            markers = ['o', 's', '^', 'D', 'v', 'p', '*', 'h', 'X', '<', '>']
            cmap = plt.get_cmap('viridis', len(unique_labels))

            for i, label in enumerate(unique_labels):
                idx = labels == label
                current_marker = markers[i % len(markers)]
                
                # Plot just this cluster's points (Assuming data is at least 2D)
                # If your data has many dimensions, you might want to apply PCA first before scatter plotting
                self.ax_cluster.scatter(
                    plot_data[idx, 0],       
                    plot_data[idx, 1],       
                    color=cmap(i),           
                    marker=current_marker,   
                    s=60,                  
                    edgecolor='k',         
                    label=f"Cluster {label}" 
                )

            self.ax_cluster.set_title(title, fontsize=12, fontweight='bold')
            self.ax_cluster.set_xlabel(xlabel, fontsize=10)
            self.ax_cluster.set_ylabel(ylabel, fontsize=10)
            self.ax_cluster.grid(True, linestyle='--', alpha=0.5)

            legend = self.ax_cluster.legend(title="Clusters", loc="upper right", fontsize=8)
            self.ax_cluster.add_artist(legend)

            self.ax_cluster.spines['top'].set_visible(False)
            self.ax_cluster.spines['right'].set_visible(False)
            self.ax_cluster.spines['left'].set_linewidth(0.5)
            self.ax_cluster.spines['bottom'].set_linewidth(0.5)

            self.canvas_cluster.draw()
            
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

    def run_kmeans(self):
        try:
            if self.input_data is not None:
                kmeans = KMeans(n_clusters=self.kmeans_clusters.get(), random_state=42)
                labels = kmeans.fit_predict(self.input_data)
                title = "K-means Clustering Result"  
                self.plot_clusters(self.input_data, labels, title, xlabel="Feature 1", ylabel="Feature 2")
                messagebox.showinfo("Success", "K-means Clustering completed.")
            else:
                messagebox.showerror("Error", "Please load data before running clustering.")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

    def run_hca(self):
        try:
            if self.input_data is not None:
                linkage_mapping = {
                    "Single Linkage": "single",
                    "Complete Linkage": "complete",
                    "Average Linkage": "average",
                    "Ward's Method": "ward"
                }
                method = self.hca_method.get()
                hca = AgglomerativeClustering(n_clusters=self.hca_clusters.get(), linkage=linkage_mapping[method])
                labels = hca.fit_predict(self.input_data)
                title = f"{method} Hierarchical Clustering Result"  
                self.plot_clusters(self.input_data, labels, title, xlabel="Feature 1", ylabel="Feature 2")
                messagebox.showinfo("Success", f"{method} Hierarchical Clustering completed.")
            else:
                messagebox.showerror("Error", "Please load data before running clustering.")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

    # ==========================================
    # NEW: DENDROGRAM GENERATOR
    # ==========================================

    def show_dendrogram(self):
        try:
            if self.input_data is not None:
                # Map the UI dropdown names to scipy's linkage method names
                linkage_mapping = {
                    "Single Linkage": "single",
                    "Complete Linkage": "complete",
                    "Average Linkage": "average",
                    "Ward's Method": "ward"
                }
                method = self.hca_method.get()
                scipy_method = linkage_mapping[method]

                self.ax_cluster.clear()
                
                # Compute the linkage matrix using scipy
                Z = linkage(self.input_data, method=scipy_method)
                
                # --- THE FIX: Aggressively truncate the tree to make it readable ---
                dendrogram(
                    Z, 
                    ax=self.ax_cluster, 
                    truncate_mode='lastp',  # Only show the last 'p' merged clusters
                    p=40,                   # Maximum number of leaf nodes to display at the bottom
                    leaf_rotation=90.,      # Rotate the text vertically
                    leaf_font_size=9.,      # Make the font a bit smaller
                    show_contracted=True    # Show little dots where branches were collapsed
                )
                
                # Style the plot
                self.ax_cluster.set_title(f"Dendrogram ({method} - Truncated)", fontsize=12, fontweight='bold')
                
                # Update X label to explain that numbers in parentheses are cluster sizes, not single samples
                self.ax_cluster.set_xlabel("Sample Index or (Number of Samples in Cluster)", fontsize=10)
                self.ax_cluster.set_ylabel("Distance", fontsize=10)
                self.ax_cluster.grid(False) # Turn off grid for a cleaner tree
                
                # Adjust layout so the rotated labels at the bottom don't get cut off
                self.fig_cluster.subplots_adjust(bottom=0.2)
                
                self.canvas_cluster.draw()
            else:
                messagebox.showerror("Error", "Please load data before plotting the dendrogram.")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred plotting the dendrogram: {e}")
    ##################################### end of cluster_analysis_ TAB #####################################

###################################  linear_graph tab ############################

