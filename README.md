# SpectraFind

> **A comprehensive desktop application for spectral data analysis, preprocessing, calibration modelling, and classification — built with Python & Tkinter.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![TensorFlow](https://img.shields.io/badge/TensorFlow-2.20-FF6F00?logo=tensorflow&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.7-F7931E?logo=scikitlearn&logoColor=white)
![License](https://img.shields.io/badge/License-Proprietary%20%C2%B7%20not%20open%20source-red)
![Version](https://img.shields.io/badge/Version-3.18-blue)

> **Proprietary software.** © 2026 Ayudyog Private Limited. The source is published for transparency only and is
> not licensed for copying, building, modification or redistribution. See [LICENSE](LICENSE).
> **Download SpectraFind:** https://ayudyog-10.github.io/spectrafind/ · **User manual:** [docs/USER_MANUAL.md](docs/USER_MANUAL.md)

---

## 📌 Overview

**SpectraFind** is a full-featured desktop application designed for scientists and engineers working with spectroscopic data (NIR, MIR, UV-Vis, Raman, etc.). It provides an end-to-end workflow — from loading raw spectral data and wavelength files, through preprocessing and explorative analysis, to building regression/classification models and generating reports.

### Key Highlights

- 🔐 **Offline licence**: Gmail registration, 30-day free trial, renewal via info@metaspeq.com (see `docs/LICENSING.md`)
- 📂 **Flexible Data Loading** — supports Excel (`.xlsx`) and CSV (`.csv`) with configurable header, reference, and spectrum column ranges
- ⚙️ **Preprocessing Pipeline Builder** — chain operations like SNV, MSC, Savitzky–Golay smoothing, derivatives, baseline correction, and more
- 🔍 **Explorative Methods** — PCA, MCR, NMF, Factor Analysis with interactive 2D/3D score plots
- 🧠 **Regression Modelling** — PLS, ANN (Keras), KNN, SVM, XGBoost, Random Forest, Decision Tree, Linear Regression with hyperparameter tuning
- 📊 **Classification** — SIMCA, LDA, SVC, Random Forest, XGBoost, KNN, Logistic Regression
- 🧩 **Cluster Analysis** — K-Means, Hierarchical Clustering (HCA), Dendrogram visualization
- ✅ **Method Validation (ICH Q2(R2))** — locked protocol with acceptance criteria, specificity, range, accuracy, precision (ANOVA), QL, robustness, DD-SIMCA identification challenge, PDF report with hashes
- ✅ **Any spectral format** — CSV/TSV/TXT/Excel in any layout (spectra in rows or columns, wavelength/wavenumber headers detected), JCAMP-DX (incl. compressed), Thermo/GRAMS SPC, Bruker OPUS, Thermo OMNIC SPA, ASD, Ocean ProcSpec, MATLAB, folders and ZIPs; spectra from other instrument grids interpolated onto the model's grid (never extrapolated). Closed formats (FOSS, Unscrambler …): export CSV or JCAMP-DX
- ✅ **AI assistant (bring your own key)** — drop data (files, folders, ZIPs, Google Drive link); Claude, ChatGPT, Gemini, DeepSeek, Groq, OpenRouter or offline Ollama plans the analysis and calls SpectraFind's own functions (typed, validated inputs); every step that changes anything needs a named person's approval; hash-chained audit trail; the model never receives spectra; keys in the OS keychain
- ✅ **Claude Desktop (MCP)** — optional local MCP server (`SpectraFind --mcp`): Claude Desktop drives SpectraFind with the same validated tools; licence-gated, folder allow-list, audit trail. See [docs/MCP.md](docs/MCP.md)
- ✅ **Light, dark or system appearance** — switch in the sidebar
- ✅ **Built-in help** — searchable user manual, FAQs, F1 context help on every page, support e-mail with diagnostics, update check, manual as PDF
- ✅ **Corporate PDF reports** — cover block, document ID, page X of Y, Ayudyog trademark footer, signature table
- 📈 **Data Visualization** — Q², R²pred, LOO cross-validation score plots with PDF report export
- 🌈 **Linear Graph** — Custom linear plotting tools
- 📊 **Statistical Tests** — t-tests, F-test, Levene, Bartlett, Kolmogorov–Smirnov tests with scatter plots

---

## 🖥️ Screenshots

*Launch the application to see the modern tabbed interface with interactive plots, data tables, and summary statistics.*

---

## 🚀 Getting Started

> **Users:** download the installer from the [download page](https://ayudyog-10.github.io/spectrafind/). The
> instructions below are for Ayudyog developers and licensed customers with written permission to build from
> source (see [LICENSE](LICENSE)).

### Prerequisites

- **Python 3.10+** (tested with Python 3.10 – 3.12)
- **Windows OS** (primary target; uses Windows-specific DPI and taskbar APIs)
- **pip** package manager

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/Ayudyog-10/calibration_python_all_v3.15_login_multi_ref.git
   cd calibration_python_all_v3.15_login_multi_ref
   ```

2. **Create a virtual environment** (recommended)
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirement.txt
   ```

4. **Run the application**
   ```bash
   python main.py
   ```

> **Note:** The application loads a default wavelength file (`wavelength_real.xlsx`) on startup. Make sure this file is present in the project root directory.

---

## 📁 Project Structure

```
calibration_python_all_v3.15_login_multi_ref/
│
├── main.py                     # Application entry point
├── requirement.txt             # Python dependencies
├── build_nuitka.bat            # Nuitka build script (Windows .exe)
├── LOGO.ico                    # Application icon
├── LOGO.png                    # Application logo
├── wavelength_real.xlsx        # Default wavelength reference file
│
├── auth/                       # Authentication module
│   ├── __init__.py
│   ├── license_client.py       # Offline licence: signature check, server calls (no UI)
│   ├── license_window.py       # Registration / expired / renewal screens
│   └── agreement.py            # Beta licence agreement modal
│
├── config/                     # Configuration module
│   ├── __init__.py
│   ├── constants.py            # App-wide constants (colors, fonts, IDs)
│   └── settings.py             # DPI settings, asset path resolution
│
├── ui/                         # User Interface module
│   ├── __init__.py
│   ├── app.py                  # CalibrationApp — main orchestrator class
│   ├── styles.py               # Tkinter/ttk style definitions
│   └── tabs/                   # Tab mixin modules
│       ├── __init__.py
│       ├── load_data_tab.py        # 📂 Load Data — file import, preview, wavelength cutting
│       ├── preprocessing_tab.py    # ⚙️ Preprocessing — SNV, MSC, SG, derivatives, pipeline
│       ├── explorative_tab.py      # 🔍 Explorative — PCA, MCR, NMF, Factor Analysis
│       ├── classification_tab.py   # 📊 Classification — SIMCA, LDA, SVC, RF, XGB, KNN
│       ├── cluster_tab.py          # 🧩 Cluster Analysis — K-Means, HCA, Dendrogram
│       ├── model_tab.py            # 🧠 Model — PLS, ANN, KNN, SVM, XGBoost, RF, DT, LR
│       ├── linear_graph_tab.py     # 🌈 Linear Graph — custom linear plotting
│       ├── data_viz_tab.py         # 📈 Data Visualization — Q², R²pred, PDF reports
│       └── statistical_test_tab.py # 📊 Statistical Tests — t-test, F-test, KS test
│
└── build/                      # Nuitka build output directory
```

---

## 🔧 Application Tabs

### 1. 📂 Load Data

| Feature | Description |
|---------|-------------|
| **File Import** | Load `.xlsx` or `.csv` files with optional header row detection |
| **Column Configuration** | Specify start/end columns for Reference and Spectrum data |
| **Data Preview** | Interactive Treeview table showing current data |
| **Summary Statistics** | Descriptive stats — Mean, Median, Std Dev, Skewness, Kurtosis, RMS, etc. |
| **Spectra Plot** | Plot absorbance vs. wavelength with color-coded reference groups |
| **Wavelength Cutter** | Select and extract specific wavelength ranges |
| **Refresh Tables** | Refresh Data Table & Summary Stats with the **current** (post-update) dataset |
| **Reset to Original** | Restore data to the originally loaded state |

### 2. ⚙️ Preprocessing

| Feature | Description |
|---------|-------------|
| **Savitzky–Golay Smoothing** | Configurable window size and polynomial order |
| **Derivatives** | 1st and 2nd derivative with SG parameters |
| **SNV** | Standard Normal Variate normalization |
| **MSC** | Multiplicative Scatter Correction |
| **Baseline Correction** | Multiple baseline correction methods |
| **Pipeline Builder** | Chain multiple preprocessing steps in sequence |
| **Live Preview** | Real-time plot of preprocessed spectra |

### 3. 🔍 Explorative Methods

| Feature | Description |
|---------|-------------|
| **PCA** | Principal Component Analysis with 2D/3D score plots |
| **MCR / NMF** | Multivariate Curve Resolution & Non-negative Matrix Factorization |
| **Factor Analysis** | Factor extraction and loading visualization |

### 4. 📊 Classification

| Algorithm | Description |
|-----------|-------------|
| **SIMCA** | Soft Independent Modelling of Class Analogy |
| **LDA** | Linear Discriminant Analysis |
| **SVC** | Support Vector Classification |
| **Random Forest** | Ensemble tree-based classification |
| **XGBoost** | Gradient boosted tree classification |
| **KNN** | K-Nearest Neighbors classification |
| **Logistic Regression** | Linear classification model |

### 5. 🧩 Cluster Analysis

| Feature | Description |
|---------|-------------|
| **K-Means** | Partition-based clustering with PCA visualization |
| **HCA** | Hierarchical Agglomerative Clustering |
| **Dendrogram** | Hierarchical tree visualization |

### 6. 🧠 Model (Regression)

| Algorithm | Description |
|-----------|-------------|
| **PLS** | Partial Least Squares Regression |
| **ANN** | Artificial Neural Network (Keras/TensorFlow) |
| **KNN** | K-Nearest Neighbors Regression |
| **SVM / SVR** | Support Vector Regression |
| **XGBoost** | Gradient Boosted Regression |
| **Random Forest** | Ensemble tree-based regression |
| **Decision Tree** | Single tree regression |
| **Linear Regression** | Standard linear regression |
| **Model Save/Load** | Data-only `.sfmodel` files with recorded preprocessing, T²/Q out-of-model limits and validation results (old `.pkl`/`.joblib` open after a warning) |
| **PDF Reports** | Export model results to PDF |

### 7. 🌈 Linear Graph

Custom linear plotting tools for visualizing relationships between variables.

### 8. 📈 Data Visualization

| Feature | Description |
|---------|-------------|
| **Q² Score** | Cross-validated predictive ability |
| **R²pred** | External validation score |
| **LOO Cross-Validation** | Leave-One-Out validation plots |
| **PDF Report Export** | Generate publication-ready PDF reports |

### 9. 📊 Statistical Tests

| Test | Description |
|------|-------------|
| **t-test** | Compare means between two groups |
| **F-test** | Compare variances between groups |
| **Levene's Test** | Equality of variances (robust) |
| **Bartlett's Test** | Equality of variances (parametric) |
| **KS Test** | Kolmogorov–Smirnov distribution comparison |
| **Scatter Plots** | Visual comparison of predicted vs. actual values |

---

## 🔐 Authentication

The application includes a built-in login system:

- **Licence registration** with an e-mail code; works offline after activation (docs/LICENSING.md)
- **Encrypted credential storage** using `cryptography.fernet`
- **Device fingerprinting** (hostname, MAC address) for license management
- **Session persistence** with auto-login support

> **Setup:** No Google credentials are needed in the app. Deploy `license_server/` as an Apps Script web app and set its URL in `config/license_config.py` (see `docs/LICENSING.md`).

---

## 🏗️ Building an Executable

### Using Nuitka (Recommended)

```bash
# Run the included batch script
build_nuitka.bat
```

Or manually:

```bash
python -m nuitka ^
    --assume-yes-for-downloads ^
    --onefile ^
    --windows-console-mode=disable ^
    --windows-icon-from-ico=LOGO.ico ^
    --include-data-files=LOGO.ico=LOGO.ico ^
    --include-data-files=LOGO.png=LOGO.png ^
    --enable-plugin=tk-inter ^
    --output-dir=build ^
    main.py
```

> ⚠️ **Build time:** Expect 10–30+ minutes due to TensorFlow and large dependency tree.

The compiled executable will be output to the `build/` directory.

---

## 📦 Key Dependencies

| Package | Purpose |
|---------|---------|
| `numpy`, `pandas` | Data manipulation |
| `scikit-learn` | ML algorithms (PLS, PCA, KNN, SVM, RF, etc.) |
| `tensorflow`, `keras` | Neural network models (ANN) |
| `xgboost` | Gradient boosting models |
| `matplotlib`, `seaborn` | Plotting & visualization |
| `scipy` | Signal processing, statistical tests |
| `cryptography` | Verifies the signed licence offline |
| `cryptography` | Encrypted credential storage |
| `reportlab`, `fpdf` | PDF report generation |
| `openpyxl` | Excel file I/O |
| `factor_analyzer` | Factor Analysis |
| `shap`, `lime` | Model interpretability |
| `scikit-image`, `opencv-python` | Image processing utilities |
| `numba` | JIT-compiled numerical functions |

For a complete list, see [`requirement.txt`](requirement.txt).

---

## 🏛️ Architecture

The application uses a **mixin-based architecture** where each tab is implemented as a separate mixin class:

```
CalibrationApp
├── StylesMixin              → UI theme & ttk styles
├── LoadDataTabMixin         → Data loading & preview
├── PreprocessingTabMixin    → Signal preprocessing pipeline
├── ExplorativeTabMixin      → PCA, MCR, Factor Analysis
├── ClassificationTabMixin   → Classification models
├── ClusterTabMixin          → Clustering analysis
├── ModelTabMixin            → Regression models
├── LinearGraphTabMixin      → Linear plotting
├── DataVizTabMixin          → Validation & visualization
└── StatisticalTestTabMixin  → Hypothesis testing
```

All mixins share state through `self.*` attributes on the single `CalibrationApp` instance, enabling seamless data flow between tabs.

---

## 📝 Usage Workflow

```
1. Login       → Authenticate with your credentials
2. Load Data   → Import spectral data (.xlsx / .csv) + wavelength file
3. Configure   → Set header, reference columns, and spectrum columns
4. Preprocess  → Apply SNV, MSC, SG smoothing, derivatives, etc.
5. Explore     → Run PCA / MCR to understand data structure
6. Model       → Build regression or classification models
7. Validate    → Use cross-validation, Q², R²pred
8. Export      → Save models (.sfmodel), predictions (.xlsx), reports (.pdf)
```

---

## 🤝 Contributions

This repository does not accept pull requests. To report a problem or suggest an improvement, use **Help → Contact
support** in the application. Anything you send may be used by Ayudyog Private Limited without restriction (LICENSE §4).

---

## 📄 Licence and intellectual property

SpectraFind™ is proprietary software and the intellectual property of **Ayudyog Private Limited**, Kolkata, India.
SpectraFind™ is a trademark of Ayudyog Private Limited. © 2026 Ayudyog Private Limited. All rights reserved.

* **Source code** ([LICENSE](LICENSE)): visible for evaluation, security review and audit only. It is **not
  open source**: no copying, building, modifying, redistributing, use in other products or use as AI training data
  without written permission.
* **Installed application** ([EULA.txt](EULA.txt)): the end user licence agreement accepted at installation.
* **Third-party components** ([NOTICE](NOTICE)): open-source libraries used under their own licences.

---

## 📧 Contact

For support, bug reports, or feature requests, please contact the development team.

---

<p align="center">
  <b>SpectraFind v3.15</b><br>
  Built with ❤️ using Python, Tkinter, scikit-learn, TensorFlow & Matplotlib
</p>
