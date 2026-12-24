# SpectraFind v3.16: feature audit and market comparison

*December 2026. Based on reading the source of every calibration version available (v1 – v3.6 on Google
Drive, v3.13 – v3.15 on GitHub, v3.16 on branch `offline-license`). v3.12 and "3.16 main.exe" (Aug 2026) exist on
Drive only as built .exe files, with no source anywhere, so their contents could not be checked.*

## 1. What v3.16 has

| Area | v3.16 |
|---|---|
| Data | Excel/CSV import with configurable header, reference-column and spectrum ranges; **multiple reference columns** (multi-output models); wavelength file; summary statistics (mean, median, SD, min, max, skew, kurtosis); "reset to original data" |
| Preprocessing | Pipeline builder chaining SNV, MSC, Savitzky–Golay smoothing, 1st/2nd derivative, max / area / unit-vector normalisation, row-offset "mean centering", PCA compression; multiple wavelength partitions with presets; before/after wavelength-selection option |
| Exploratory | PCA (explained variance, 2D/3D scores, 2D/3D loadings), varimax-rotated PCA, NMF, factor analysis, "MCR" (implemented as NMF), k-means, hierarchical clustering with dendrogram |
| Regression | PLS (component choice by CV), ANN (Keras), KNN, SVR, XGBoost, random forest, decision tree, linear regression; grid search for hyper-parameters |
| Classification | SIMCA, LDA, SVC, random forest, XGBoost, logistic regression, KNN |
| Validation | Train/test split (grouped by reference value for PLS), k-fold CV, LOO, R², RMSE, RMSEC/RMSECV/RMSEP-style statistics, bias, Q², R²pred, reference-vs-predicted plots |
| Statistics | Paired / equal- / unequal-variance t-tests, F-test, Levene, Bartlett, Kolmogorov–Smirnov |
| Output | Data-only model file (.sfmodel) with model, scaler, recorded preprocessing, T²/Q limits and validation results; prediction with out-of-model flags and independent validation; Excel exports; DOCX/PDF reports |
| Licensing (new) | Offline use with signed licence, Gmail registration, 30-day trial, renewal via sheet or Razorpay online payment |

## 2. Features in earlier versions that v3.16 does not have

96 functions from v1 – v3.6 are absent from v3.16. Most were **replaced** by something better:

* Username/password login and the Google-key login (v3 – v3.15) → offline licence (v3.16).
* Separate SNV / MSC / SG / derivative / "all preprocess" / wavelength tabs → the preprocessing pipeline builder.
* Six per-model "test" functions (`pls_model_for_test`, `ANN_model_for_test`, …) → one universal model tester.
* Separate linear-regression tab (`create_lr_tab`) → linear regression in the model tab.
* Descriptive-statistics tab → summary statistics in the load-data tab.

These are **real capabilities that were dropped** (all were last present in v3.6, Jul 2025):

| Dropped feature | Was in | What it did | Recommendation |
|---|---|---|---|
| **Instrument data capture** (Capture, Measuring, Entry tabs) | v1 – v3.6 | Drove the Hamamatsu spectrometer through `ClassLibrary99.dll`: exposure / averaging, dark and reference capture, absorbance; controlled lamp, fan and motor over Arduino serial | Keep out of the calibration app. METASPEQ Studio now does acquisition (it reuses the same DLL call sequence). Make sure Studio exports a file that v3.16 loads directly |
| **IoT / environment monitor** | v3.1 – v3.6 | Live temperature and humidity from the Arduino (`T:..,H:..`), logged to Excel | Same: it belongs with acquisition (Studio). Keep temperature/humidity as optional columns on import so they can be used as covariates |
| **Explainable AI** (SHAP, LIME) | v3 – v3.6 | Per-sample and global explanations for ANN/RF/XGBoost models | **Restore.** Buyers expect variable-importance for non-linear models. Add it next to VIP for PLS |
| **PLS-DA** (`plsr_classification`) | v1 – v3.6 | PLS regression on class dummies | **Restore.** It is the standard spectroscopic classifier, missing only from v3.13 onwards |
| **PCR classification, PCA-LDA** | v1 – v3.6 | PCA scores fed into regression / LDA | Restore PCA-LDA; add PCR as a **regression** method too |
| **PCA classification** (`pca_classification`, `…2`) | v1 – v3.6 | Class assignment in PCA space | Covered by SIMCA; drop |
| **Combine data** | v1 – v3.6 | Merge several CSV/Excel files into one dataset | **Restore**: merging scan sessions is a routine step |
| **Coefficient export with dialog** (`save_coefficients`, LR coefficients) | v1 – v3.6 | Save PLS / LR coefficients where the user chooses | v3.16 still writes `plsr_coefficients.xlsx`, but silently, into whatever folder the program started in. Restore the save dialog |

Two labels in v3.16 are misleading and should be fixed:

* **"Mean centering"** subtracts each spectrum's own mean (a baseline-offset correction). In chemometrics,
  mean centering means subtracting the *column* (per-wavelength) mean. Rename it "offset correction" and add true
  column mean-centering and autoscaling.
* **"MCR"** is non-negative matrix factorisation. Either rename it or implement MCR-ALS with constraints.

## 3. Comparison with enterprise chemometrics software

Compared with the three general-purpose leaders (other platforms in §3.7): **CAMO/AspenTech The Unscrambler X**, **Eigenvector
PLS_Toolbox / Solo**, and **Sartorius SIMCA** (with MODDE and SIMCA-online). Vendor-bundled packages (Bruker OPUS
QUANT, Thermo TQ Analyst, Metrohm Vision Air, FOSS WinISI) cover a subset for their own instruments. Competitor
entries reflect their published feature sets as I know them. Confirm specifics with the vendors before quoting them
to customers.

Legend: ✅ present · ◐ partial · ❌ absent

### 3.1 Data types and import

| Capability | SpectraFind v3.16 | Unscrambler X | PLS_Toolbox / Solo | SIMCA |
|---|---|---|---|---|
| Generic tables (CSV / Excel) | ✅ | ✅ | ✅ | ✅ |
| Vendor spectral formats (SPC, JCAMP-DX, OPUS, ASD, …) | ❌ | ✅ | ✅ | ◐ |
| NIR / MIR / FTIR / Raman / UV-Vis spectra | ◐ any table, no format readers | ✅ | ✅ | ✅ |
| Fluorescence EEM (3-way data, PARAFAC) | ❌ | ◐ | ✅ | ❌ |
| Chromatography / MS / NMR (alignment, binning, peak tables) | ❌ | ◐ | ✅ | ◐ |
| Hyperspectral / chemical imaging | ❌ | ✅ | ✅ (MIA_Toolbox) | ❌ |
| Process / batch time-series data | ❌ | ✅ | ✅ | ✅ |
| Missing-value handling | ❌ | ✅ | ✅ | ✅ |

### 3.2 Preprocessing

| Capability | SpectraFind | Unscrambler | PLS_Toolbox | SIMCA |
|---|---|---|---|---|
| SNV, MSC, SG smoothing / derivatives, normalisations | ✅ | ✅ | ✅ | ✅ |
| Column mean-centering, autoscaling, Pareto | ❌ (see §2) | ✅ | ✅ | ✅ |
| EMSC, detrend, baseline correction (polynomial, AsLS / Whittaker) | ❌ | ✅ | ✅ | ◐ |
| OSC / EPO / GLSW (remove interfering variation) | ❌ | ◐ | ✅ | ✅ (OPLS) |
| Peak alignment (COW, icoshift), binning | ❌ | ◐ | ✅ | ◐ |
| Raman cosmic-ray / fluorescence background removal | ❌ | ◐ | ✅ | ❌ |
| Saved, reusable pipelines applied at prediction | ✅ | ✅ | ✅ | ✅ |

### 3.3 Exploration and diagnostics

| Capability | SpectraFind | Unscrambler | PLS_Toolbox | SIMCA |
|---|---|---|---|---|
| PCA scores / loadings / variance | ✅ | ✅ | ✅ | ✅ |
| Hotelling T², Q residuals, influence plots, outlier limits | ❌ | ✅ | ✅ | ✅ |
| MCR-ALS with constraints | ❌ (NMF only) | ✅ | ✅ | ❌ |
| PARAFAC / Tucker (multi-way) | ❌ | ◐ | ✅ | ❌ |
| Clustering (k-means, HCA) | ✅ | ✅ | ✅ | ◐ |
| Interactive brushing / linked plots, sample exclusion from plots | ❌ | ✅ | ✅ | ✅ |

### 3.4 Calibration models

| Capability | SpectraFind | Unscrambler | PLS_Toolbox | SIMCA |
|---|---|---|---|---|
| PLS1 / PLS2 | ✅ (multi-ref) | ✅ | ✅ | ✅ |
| PCR, MLR | ◐ (MLR only) | ✅ | ✅ | ◐ |
| OPLS / O2PLS | ❌ | ❌ | ◐ | ✅ |
| Locally weighted / local PLS | ❌ | ◐ | ✅ | ❌ |
| Ridge / lasso / elastic net, Gaussian process | ❌ | ❌ | ◐ | ❌ |
| SVM, ANN, random forest, XGBoost, KNN | ✅ | ◐ | ✅ | ❌ |
| Variable selection (VIP, iPLS, GA, CARS, sMC) | ❌ | ◐ | ✅ | ◐ |
| Classification: SIMCA, LDA, kNN, SVM | ✅ | ✅ | ✅ | ✅ |
| Classification: PLS-DA / OPLS-DA | ❌ (dropped) | ✅ | ✅ | ✅ |
| Confusion matrix, sensitivity / specificity, ROC | ❌ | ✅ | ✅ | ✅ |

### 3.5 Validation (where regulators and auditors look first)

| Capability | SpectraFind | Unscrambler | PLS_Toolbox | SIMCA |
|---|---|---|---|---|
| Random split, k-fold, LOO | ✅ | ✅ | ✅ | ✅ |
| CV grouped by sample / replicate / batch | ◐ (PLS split only; the CV R² is not grouped) | ✅ | ✅ | ✅ |
| Kennard–Stone / duplex representative splits | ❌ | ✅ | ✅ | ✅ |
| RMSEC / RMSECV / RMSEP, bias, SEP | ✅ | ✅ | ✅ | ✅ |
| RPD / RPIQ, slope / offset tests | ❌ | ✅ | ✅ | ◐ |
| Permutation tests, CV-ANOVA (overfitting checks) | ❌ | ◐ | ✅ | ✅ |
| Prediction uncertainty / intervals, out-of-model warnings at prediction | ❌ | ✅ | ✅ | ✅ |

### 3.6 Deployment, compliance and workflow

| Capability | SpectraFind | Unscrambler | PLS_Toolbox | SIMCA |
|---|---|---|---|---|
| Model export for prediction | ✅ (pickle / joblib) | ✅ | ✅ (Solo_Predictor, model exporter) | ✅ (SIMCA-online) |
| Safe model file format | ❌ pickle can run code when opened | ✅ | ✅ | ✅ |
| Calibration transfer between instruments (PDS, DS, SBC) | ❌ | ◐ | ✅ | ❌ |
| Model updating / maintenance tracking | ❌ | ◐ | ✅ | ✅ |
| Design of experiments | ❌ | ✅ | ◐ | ✅ (MODDE) |
| Multivariate SPC / batch monitoring | ❌ | ✅ | ✅ | ✅ |
| 21 CFR Part 11: audit trail, user roles, e-signatures | ❌ | ✅ | ◐ | ✅ |
| Project files saving the whole analysis | ❌ | ✅ | ✅ | ✅ |
| Scripting / batch automation | ❌ | ◐ | ✅ (MATLAB) | ◐ |
| Automated reports | ◐ (DOCX/PDF scores) | ✅ | ✅ | ✅ |

### 3.7 Other platforms worth knowing

From the platform notes you shared (vendor documentation and the chemotools / DD-SIMCA papers they cite):

| Platform | What stands out | What it means for SpectraFind |
|---|---|---|
| **Eigenvector Model_Exporter and Solo_Predictor** | Trained model plus its exact preprocessing exported as MATLAB, **Python** or XML code that returns predictions **with T², Q and contributions**, without a runtime licence. Solo_Predictor is a headless prediction server (sockets, .NET, watched folders) with on-the-fly calibration transfer | Separate model building from prediction: a small "SpectraFind Predictor" (or METASPEQ Studio) that loads a signed, data-only model and always returns diagnostics with the result |
| **Infometrix Pirouette** | PCA, PLS, PCR, CLS, SIMCA, KNN, HCA, MCR; **linked plots** across views, sample "cloaking", decision diagrams of T² (in-model) vs Q (out-of-model) limits | Linked brushing and a T²–Q decision plot are the most visible gaps in SpectraFind's exploration tabs |
| **Infometrix InStep and LineUp** | Watched-folder prediction engine with **hierarchical decision trees** (classify first, then route to the right PLS model), HTML reports and SPC charts. LineUp aligns chromatographic retention times before modelling | Model routing (identify material → apply its quantitative model) is a natural feature for multi-product labs. Alignment is needed before GC/LC data can be modelled |
| **Infometrix IPAK** | SDK embedding the calculation engine in third-party instrument software | Same idea as offering SpectraFind's prediction engine as a Python package for instrument makers |
| **Sartorius SIMCA** | OPLS / OPLS-DA, multiblock, **batch evolution** ("golden batch"), contribution plots for root cause, Python extensions | OPLS and contribution plots are standard in pharma PAT; batch monitoring is a later, separate product |
| **AspenTech Unscrambler** | DoE combined with multivariate analysis; Coomans and membership plots for class models; Process Pulse for plant deployment | Coomans / membership plots are cheap to add to SpectraFind's SIMCA output |
| **Mestrelab Mnova** (Advanced Chemometrics plugin) | NMR, LC/GC-MS and vibrational spectra processed (peak picking, alignment, binning) next to PCA, PLS, SIMCA | Shows the value of format readers plus processing in one tool for "all data types" |
| **chemotools** (Python, open source, MIT) | scikit-learn transformers: SNV, MSC, EMSC, AirPLS, ArPLS, Whittaker, polynomial/spline baselines, Savitzky–Golay and Norris–Williams derivatives, transmittance/reflectance/absorbance/Kubelka–Munk conversion, **DS and PDS** calibration transfer, x-axis interpolation, **spectral augmentation** | The fastest way to close SpectraFind's preprocessing and transfer gaps: it is Python and sklearn-compatible like SpectraFind. Check the licence terms and validate each transformer against reference results before relying on it in GMP work |
| **CAT (R)** | Menu-driven PCA, PLS, PCR, discriminant analysis, variable selection, DoE | Free academic competitor; SpectraFind must be easier and better documented |
| **Web DD-SIMCA** | Browser-based data-driven SIMCA with acceptance / rejection boundaries for one-class classification | DD-SIMCA is the modern standard for identification (one-class) methods. Adding it fits the FDA NIR guidance's expectations for qualitative methods |

Positioning: open-source stacks (chemotools + scikit-learn, CAT, DD-SIMCA) match much of the science for free,
but need coding and offer no validation package, audit trail or support. SpectraFind's opening is the space between:
**a no-code desktop tool with modern ML, built-in regulatory reporting and Part 11 controls, at a far lower price
than the enterprise suites.**

### 3.8 Where SpectraFind is ahead

* **Modern machine learning out of the box**: XGBoost, ANN with grid search, random forest and SVM sit alongside PLS.
  SIMCA and Unscrambler offer little of this. PLS_Toolbox has it, but needs MATLAB unless you buy Solo.
* **Multiple reference columns** modelled together, with one click.
* **Price and licensing model**: a free 30-day trial with offline use and renewal by email (or online payment, see §5).
* **Python base**: scikit-learn, TensorFlow and XGBoost ecosystems, so new methods are cheap to add.

## 4. Priorities to reach enterprise level

The regulatory work (ICH Q2(R2)/Q14, FDA NIR guidance, 21 CFR Part 11) is planned in detail in
`docs/REGULATORY_COMPLIANCE.md`. Combined order:

1. **Correct the science** (compliance phase 1): remove the invented robustness figure and fix DL/QL, accuracy,
   specificity and precision; group every split and CV by sample ID; Kennard–Stone; T²/Q limits checked on every
   prediction; data-only signed model files.
2. **Restore what was dropped**: PLS-DA, PCA-LDA, SHAP/LIME explanations, combine data, coefficient export dialog.
3. **Preprocessing and transfer** (consider chemotools): column mean-centering / autoscaling (rename the row
   "mean centering"), EMSC, detrend, AsLS/AirPLS/Whittaker baselines, OSC/EPO, DS/PDS calibration transfer,
   spectral augmentation.
4. **ICH Q2(R2) / FDA NIR validation module** (compliance phase 2): protocol with acceptance criteria, all
   validation characteristics, qualitative-method challenge (with DD-SIMCA), submission-style report.
5. **Diagnostics and models**: T²–Q decision plot, linked brushing, contribution plots, VIP / iPLS selection, PCR,
   OPLS / OPLS-DA, confusion matrix / ROC, Coomans and membership plots.
6. **Part 11 / Annex 11 controls** (compliance phase 3): project database, users and roles, hash-chained audit
   trail, review/approval with e-signatures, compliance mode.
7. **Deployment**: a separate predictor (or METASPEQ Studio) that loads signed models and always reports
   diagnostics; model routing (identify, then quantify); export of model + preprocessing as Python code.
8. **File formats and other data types**: SPC, JCAMP-DX, OPUS, ASD readers; MCR-ALS; PARAFAC for fluorescence;
   alignment/binning for chromatography and NMR; hyperspectral images; then DoE and MSPC.
9. **Customer validation package** (compliance phase 5): URS, risk assessment, traceability, IQ/OQ scripts.

## 5. Online payment for renewals

Built with Razorpay: see `docs/LICENSING.md` → *Online payment (Razorpay)*.
