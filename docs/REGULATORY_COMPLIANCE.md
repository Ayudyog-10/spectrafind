# SpectraFind: regulatory compliance gap analysis and build plan

*December 2026. Covers ICH Q2(R2) and Q14, 21 CFR Part 11, FDA's NIR guidance, and the related pharmacopoeial,
EU and ASTM standards. Check the editions listed in §7 against the current official versions before quoting them
to customers.*

## 1. What "compliant" can honestly mean

No software is "ICH Q2(R2) compliant" or "Part 11 compliant" by itself. The **customer** validates the
analytical procedure (Q2(R2)) and the computerised system (Part 11, Annex 11, GAMP 5) for their intended use.
What a vendor can offer, and what Unscrambler, SIMCA and PLS_Toolbox/Solo market, is:

* **Technical controls** that make compliance possible (audit trail, access control, e-signatures, locked models).
* **Calculations and reports** that follow the guidelines exactly, with formulas documented.
* A **validation package** (requirements, risk assessment, test scripts, traceability) that shortens the
  customer's own validation.

Suggested product wording once the work below is done: *"SpectraFind provides the technical controls required by
21 CFR Part 11 and EU Annex 11, and generates validation reports aligned with ICH Q2(R2)/Q14, USP <1039> and the
FDA guidance on NIR analytical procedures."* Until then, the software and agreement should not claim compliance.

## 2. Fix first: misleading validation figures in v3.15 (fixed in v3.16, see phase 1)

The PLS tab (`ui/tabs/model_tab.py`, around line 5040) prints ICH-style results that are not calculated as the
guidelines define them. In a GMP setting a wrong figure is worse than none, so these must be fixed or removed
before any compliance claim:

| Printed as | How v3.16 computes it | Problem | Correct approach |
|---|---|---|---|
| Robustness ("Avg Robustness Change") | Adds random noise N(0, 0.5) to its **own predictions** and reports the change | Not a measurement: it reports invented numbers | Remove. Robustness = effect of deliberate method changes (temperature, sample presentation, instrument, operator) on real predictions, studied in development (Q14) |
| Detection limit (DL), quantitation limit (QL) | 3.3·σ / slope and 10·σ / slope, with σ = SD of **all predictions** and slope = **mean of the PLS coefficients** | σ is the spread of concentrations, not noise; the mean regression coefficient is not a calibration slope | For multivariate methods: estimate from blank / low-level replicate predictions, or from the predicted-vs-reference regression and RMSEP near the low end (see Q2(R2) and ASTM E1655 / E2617); label clearly when not applicable |
| Accuracy (% recovery) | Mean of predicted / reference × 100 | Fails at reference = 0; hides bias at the range ends | Report bias, RMSEP, SEP, and recovery per level with confidence intervals, plus a predicted-vs-reference regression (slope, intercept, their CIs) |
| Specificity check | Predicted-vs-reference scatter plot | That shows accuracy, not specificity | Specificity: regression vector and loadings interpretation, spectra of interferents / placebo, outlier diagnostics (T², Q) rejecting non-representative samples, and for identification methods, rejection of negative samples |
| Precision (repeatability) | SD of predictions grouped by identical reference value | Mixes different samples that happen to share a value | Group by **sample ID** (replicate scans / replicate preparations); intermediate precision from day, analyst and instrument factors |
| 10-fold CV R² | Ungrouped, unshuffled k-fold on all scans | Replicate scans of one sample fall on both sides | Group every CV and split by sample ID |

## 3. ICH Q2(R2) and Q14 (validation and development of analytical procedures)

Q2(R2) explicitly covers **multivariate** procedures (calibration, internal testing / cross-validation,
validation with independent samples, and model maintenance). Q14 adds development, robustness and lifecycle
management, including multivariate models.

| Requirement | SpectraFind v3.16 (✅ = done in phase 1 or 2) | To build |
|---|---|---|
| Validation protocol with **acceptance criteria set in advance** | ✅ phase 2: protocol locked with SHA-256 before results; Validation tab refuses an unlocked or changed protocol | Protocol screen: intended purpose, reportable range, criteria per characteristic; locked before results are shown; pass/fail in the report |
| **Specificity / selectivity** | ✅ phase 2: placebo/blank, interferent and T²/Q criteria; DD-SIMCA negative challenge. Loading plots still to add | Interferent / placebo spectra test, loading and regression-vector plots, T²/Q-based rejection; identification methods: positive and negative sample panels |
| **Working range** and **response** (linear or non-linear calibration model) | ✅ phase 2: slope with 95 % CI, R², range coverage. Residual plot still to add | Lower and upper range limits; predicted-vs-reference regression with CIs; residual plots across the range; coverage of the calibration space |
| **Accuracy** | ✅ phase 2: ICH minimum count, recovery overall and per level, RMSEP, bias t-test on sample means | Independent validation set; bias, RMSEP, SEP, recovery per level, CIs; bias significance test |
| **Precision**: repeatability, intermediate precision (reproducibility when relevant) | ✅ phase 2: pooled repeatability; one-way random-effects ANOVA over Day/Analyst/Instrument conditions (a full nested design per factor is not separated) | Sample-ID grouping; nested ANOVA with day / analyst / instrument factors; %RSD per level |
| **Detection / quantitation limits** (when relevant) | ✅ phase 2: from ≥3 blank measurements, optional criterion | Valid multivariate estimates, or marked not applicable |
| **Robustness** (Q14 development) | ◐ phase 2: varied conditions compared with nominal on shared samples; no DoE design or analysis yet | Design-of-experiments study on method parameters; results linked to the validation record |
| Multivariate: representative calibration set, internal testing, independent validation | ◐ | Kennard–Stone / duplex selection, grouped CV, independent test-set workflow, sample-set documentation |
| Multivariate: **outlier diagnostics for every prediction** | ✅ phase 1: T² and Q limits stored in the model, Q limit from cross-validated residuals | Hotelling T², Q residuals (or Mahalanobis distance) with limits stored in the model; prediction flagged or blocked when outside |
| **Lifecycle / model maintenance** (Q14, Q12 established conditions) | ❌ | Model versions, change log, triggers for re-validation (drift in diagnostics, new raw-material sources), comparison of old and new model on the same samples |

## 4. FDA guidance: Development and Submission of Near Infrared Analytical Procedures

The guidance sets expectations for NIR models in submissions. Main points and SpectraFind status:

| Expectation | Status | To build |
|---|---|---|
| Calibration samples span expected variation (raw-material lots, process, temperature, physical properties) | ◐ user's choice | Calibration-set coverage report: PCA/score coverage, design table, ranges of covariates |
| Reference method documented and its error considered | ❌ | Fields for reference method, its precision; report RMSEP relative to reference-method error |
| Preprocessing and wavelength selection justified | ◐ pipeline is saved | Record why each step was chosen; side-by-side comparison report of candidate pipelines |
| Model selection (number of factors) without overfitting | ◐ CV RMSE curve | Grouped CV, permutation test, documented choice rule |
| Internal (cross) validation **and** external validation with independent samples | ◐ | Independent validation workflow and report, separate from development data |
| **Spectral outlier / out-of-model checks before reporting a result** | ✅ phase 1 (flagged, not blocked) | T²/Q limits in the model; the prediction app refuses or flags results outside them |
| Qualitative (identification) methods: library, thresholds, specificity against similar materials | ✅ phase 2: DD-SIMCA with acceptance limits ("Not identified"), positive/negative challenge with sensitivity and specificity criteria | Identification library, DD-SIMCA style acceptance boundaries, negative-sample challenge report |
| Model maintenance, updates and transfer to other instruments | ❌ | Version control, change control, calibration transfer (PDS/DS), bias/slope adjustment with records |
| Documentation suitable for a submission | ◐ DOCX/PDF scores | "Method development and validation report" generator covering all of the above |

## 5. 21 CFR Part 11, EU GMP Annex 11 and data integrity (ALCOA+)

| Requirement | Reference | Status | To build |
|---|---|---|---|
| System validation | 11.10(a), Annex 11 §4, GAMP 5 | ❌ | Validation package (§6.4) |
| Accurate, complete copies for inspection, human-readable and electronic | 11.10(b) | ◐ Excel/PDF exports | Signed PDF/A reports with all metadata; full project export |
| Record protection and retention | 11.10(c) | ❌ | Project database with checksums; backups; no silent overwrite of models or results |
| Access limited to authorised individuals | 11.10(d) | ◐ licence per computer only | Local user accounts with roles (administrator, analyst, reviewer/approver) |
| **Secure, computer-generated, time-stamped audit trail** that does not obscure earlier entries | 11.10(e), Annex 11 §9 | ❌ | Append-only, hash-chained audit log of data import, exclusions, preprocessing, model build, approval, export, settings changes, logins |
| Operational and authority checks (enforced step order, who may approve) | 11.10(f)(g) | ❌ | Workflow states: draft → reviewed → approved; approved models locked |
| Device checks (valid data sources) | 11.10(h) | ❌ | Record instrument ID / file checksums on import |
| Training, accountability, documentation controls | 11.10(i)(j)(k) | ❌ | Admin guide, SOP templates, controlled release notes |
| **Electronic signatures**: name, date/time, meaning; linked to the record | 11.50, 11.70 | ❌ | Sign model approvals and reports with re-entry of credentials; signature shown on report and bound to record hash |
| Unique IDs, password controls, lockout, periodic change | 11.100, 11.300 | ❌ | Local identity store with salted hashes (Argon2/bcrypt), lockout, expiry, auto logoff |
| Data integrity: attributable, legible, contemporaneous, original, accurate (+ complete, consistent, enduring, available) | FDA Data Integrity Q&A, MHRA, PIC/S PI 041 | ❌ | Original data kept unchanged; all derived data traceable to it; no deletion, only marked exclusions with reasons |
| Security of model files | Annex 11 §12 | ❌ pickle can run code | Data-only model format with a signature (reuse METASPEQ Studio's pickle-free artifact) |

**Fit with the offline licence.** Part 11 identities must be per person, not per computer, so user accounts live
in a local project database. The Gmail licence only decides whether the program may run. An optional later step:
a lab-wide server so several computers share one audit trail.

## 6. Build plan

Ordered so each phase is usable on its own and later phases build on earlier ones.

### Phase 1: correct science — done in v3.16 (December 2026)
* ✅ Invented robustness figure removed. DL/QL only from ≥ 3 blank measurements (3.3σ/S, 10σ/S with S the
  predicted-vs-reference slope). Recovery skips zero references and is shown per level. "Specificity check"
  plot renamed "Predicted vs reference". Every report states what it does not assess.
* ✅ Optional **Sample ID column** on the Load Data tab. Every test split and every cross-validation fold
  (PLS, ANN, KNN, SVM, XGBoost, random forest, decision tree, linear regression, classification) keeps all
  measurements of a sample together. Without IDs, regression groups identical reference values; classification
  treats each measurement as its own sample (grouping by label would put whole classes in the test set).
* ✅ Test-set selection: random by sample, or **Kennard–Stone** on sample mean spectra. "Build PLS 100%" uses all
  data with grouped CV and says there is no independent test set.
* ✅ Validation statistics (`core/validation.py`): bias with t-test, SEP, RMSEP, R², predicted-vs-reference slope
  and intercept with 95 % CIs, recovery, repeatability as pooled SD of replicates. CV is on the calibration set
  only (previously it included the test samples), with scaling refitted inside each fold.
* ✅ **Independent validation**: PLS Test / prediction reads reference values (and sample IDs) from the
  prediction file and reports the same statistics, excluding spectra outside the model.
* ✅ **Hotelling T² and Q residual** limits (95 %/99 %) fitted on the calibration set and stored in every model;
  every prediction is checked and flagged "NO - investigate" when outside.
* ✅ **Preprocessing replay**: the processing actually applied (wavelength selection, MSC reference, SG settings,
  derivatives, PCA loadings…) is recorded step by step and saved with the model, then replayed on raw spectra.
  This fixes two v3.15 errors: prediction refitted PCA and MSC on the new spectra, and the saved model recorded the
  Model tab's preprocessing panel, which training never used.
* ✅ **Data-only model files (.sfmodel)**: zip of JSON + skops + Keras format + NumPy arrays, allow-listed types,
  SHA-256 for every member (changed or damaged files are refused). Old .pkl/.joblib files open only after a
  warning. Signing by a person (who approved the model) comes with electronic signatures in phase 3.
* Not done here: duplex selection (Kennard–Stone only); an ICH Q2(R2) protocol with acceptance criteria (phase 2).
* Tests: `tests/test_core.py` (18 unit tests) and `tests/app_workflow_smoke.py` (drives the real app through
  load → preprocessing → PLS → save → predict, ANN and SIMCA).

### Phase 2: ICH Q2(R2) / FDA NIR validation module — done in v3.16 (December 2026)
* New **Validation (ICH Q2)** tab: select a saved `.sfmodel` (its SHA-256 is recorded), write the protocol
  (purpose, analyte, reportable range, criteria per characteristic), and lock it with the preparer's name.
  The lock is a SHA-256 over the protocol; a protocol file changed after locking is refused, and results are
  calculated only against a locked protocol for that exact model file (`core/protocol.py`).
* Data template export; validation file columns SampleID, Reference, Type, Day, Analyst, Instrument,
  Robustness, ExpectedClass, then raw spectra. The model's own recipe, scaling and T²/Q limits are applied
  (`core/predict.py`).
* Characteristics (`core/q2r2.py`), each PASS / FAIL / INSUFFICIENT DATA: specificity (placebo/blank,
  interferents, spectra inside the model), range and response (slope CI, R², coverage), accuracy (ICH minimum
  9 determinations over 3 levels, recovery, RMSEP, bias t-test on sample means), repeatability, intermediate
  precision (random-effects ANOVA over Day/Analyst/Instrument conditions), quantitation limit, robustness.
* Identification: DD-SIMCA classifier (Classification tab, `core/models.py`) with χ² acceptance limits from
  cross-validated distances; validated with positive and negative samples (sensitivity, specificity).
* Report (`core/report.py`): PDF with model, protocol and data hashes, the locked criteria, the pass/fail table,
  per-spectrum results, formulas and a signature block; results also as JSON.
* Not done here: certified PDF/A output; a design-of-experiments robustness study; separating day, analyst and
  instrument variance in a fully nested design; electronic signatures (phase 3).
* Tests: `tests/test_validation_module.py` (8 tests) and `tests/validation_smoke.py` (drives the real app:
  PLS assay and DD-SIMCA identification validations, PDF, a changed protocol refused).

### Phase 3: Part 11 / Annex 11 technical controls
* Project database (SQLite) holding original data, derived data, models, reports.
* Local users and roles, password policy, lockout, auto logoff.
* Hash-chained, append-only audit trail with viewer and export.
* Review and approval workflow with electronic signatures; approved models locked.
* Compliance mode switch (off for research users, on for GMP labs).

### Phase 4: lifecycle (Q14, FDA NIR maintenance and transfer)
* Model versions and change control; re-validation triggers from prediction diagnostics.
* Calibration transfer (PDS, DS) and slope/bias adjustment with records.
* Old-vs-new model comparison report.

### Phase 5: validation package for customers (GAMP 5 category 4)
* User requirements specification, functional specification, risk assessment.
* Traceability matrix (requirement → test).
* IQ/OQ test scripts with expected results and reference datasets whose correct answers are documented
  (for example checked against an independent implementation).
* Release notes, known-issues list, supplier audit questionnaire answers.

## 7. Standards referenced

| Standard | Topic |
|---|---|
| ICH Q2(R2), Validation of Analytical Procedures (ICH Step 4, Nov 2023; FDA final guidance 2024) | Validation characteristics, including multivariate procedures |
| ICH Q14, Analytical Procedure Development (ICH Step 4, Nov 2023; FDA final guidance 2024) | Development, robustness, lifecycle, multivariate models |
| FDA guidance, Development and Submission of Near Infrared Analytical Procedures (final, Aug 2021) | NIR model development, validation, maintenance, submission content |
| 21 CFR Part 11 and FDA guidance Part 11 Scope and Application (2003) | Electronic records and signatures |
| FDA guidance, Data Integrity and Compliance With Drug CGMP (2018) | ALCOA+ expectations |
| EU GMP Annex 11, Computerised Systems (revision in progress) | Computerised systems in the EU |
| EMA Guideline on the use of NIR spectroscopy by the pharmaceutical industry (2014) | NIR data requirements for EU submissions |
| USP <1039> Chemometrics; USP <856> / <1856> Near-Infrared Spectroscopy; USP <1225>, <1220> | Compendial chemometrics, NIR, validation and procedure lifecycle |
| Ph. Eur. 2.2.40 (NIR spectroscopy) and 5.21 (Chemometric methods applied to analytical data) | European Pharmacopoeia equivalents |
| ASTM E1655 (multivariate IR quantitative analysis), E2617 (validation of empirical multivariate models), E1790 (NIR qualitative analysis) | Industry practice for multivariate calibration |
| ISPE GAMP 5, Second Edition (2022); FDA Computer Software Assurance guidance | Risk-based computerised-system validation |
| MHRA GxP Data Integrity Guidance (2018); PIC/S PI 041 | Data integrity inspections |
