<p align="center"><img src="site/spectrafind-logo.png" alt="SpectraFind™" width="420"></p>

<h3 align="center">From spectra to a validated calibration model</h3>

<p align="center">
  <a href="https://ayudyog-10.github.io/spectrafind/"><b>Download</b></a> ·
  <a href="https://metaspeq.com/spectrafind">Pricing</a> ·
  <a href="docs/USER_MANUAL.md">User manual</a> ·
  <a href="https://github.com/Ayudyog-10/spectrafind/releases">Release notes</a>
</p>

SpectraFind™ is desktop software for chemometrics and calibration with NIR, MIR, UV-Vis, Raman and other spectra. It takes you from
raw instrument files to a tested model, a report and predictions. It runs on your own computer, on Windows 10 or 11; a macOS version is
coming.

> **Proprietary software, not open source.** © 2026 Ayudyog Private Limited. This repository holds the installers and
> documentation, not the source code. Customers, auditors and regulators can ask to inspect the source: info@metaspeq.com.

## New in 3.22

- **Stronger record checks.** Model files, calibration transfers and locked protocols are refused if their settings, name or time were changed (3.22.3).
- **Corrected statistics.** The F-test, the normality test and the Q² / R²pred scores gave misleading results before 3.22.2; they are fixed.
- **Folders that load.** A file that cannot be read no longer stops the whole folder; SpectraFind names what it skipped.
- **ICH Q2(R2) readiness in model reports.** Each PLS report shows what its results support and what a validation must still add.
- **One assistant, nothing to choose.** METASPEQ AI (Qwen) for everyone, or Qwen on your own computer with one checkbox.
- **Goal mode.** Say what you want to reach, such as "a moisture model with RMSEP below 0.3", and approve one plan. The assistant builds
  and compares PLS models on its own and reports whether the goal was met.
- **A test on new batches.** Each batch is left out in turn, so you see how the model does on one it has not seen.

## What it does

| | |
|---|---|
| **Reads your data** | CSV, Excel and text tables in any layout, JCAMP-DX, Thermo/GRAMS SPC, Bruker OPUS, OMNIC SPA, ASD, Ocean ProcSpec, MATLAB, folders and ZIP files |
| **Prepares spectra** | SNV, MSC, Savitzky–Golay smoothing and derivatives, baseline correction, detrending |
| **Explores** | PCA, MCR, NMF, factor analysis, clustering, statistical tests |
| **Predicts values** | PLS, SVM, random forest, XGBoost, neural networks and more, with replicate scans of a sample kept together in every test |
| **Classifies** | SIMCA, DD-SIMCA, LDA, SVM, random forest, XGBoost, KNN, logistic regression |
| **Shows uncertainty** | 90 % prediction intervals for PLS, and a warning for spectra unlike the calibration |
| **Moves models between instruments** | Direct and piecewise direct standardisation, slope and bias correction |
| **Validates methods** | ICH Q2(R2) protocols locked before results are seen, with PDF reports and signature blocks |
| **Keeps records** | Hash-chained audit trail of the assistant's work, and a declaration of the 21 CFR Part 11 controls it provides ([details](docs/PART11.md)) |

## The AI assistant (optional)

Describe the analysis in plain words. The language model only plans the steps: every figure is calculated by SpectraFind, and your
spectra are not sent to it.

- **You stay in control.** Steps that change data or write files wait for a named person's approval. In goal mode, one approval covers the
  plan you were shown; excluding spectra, saving and predicting still ask each time.
- **METASPEQ AI** (Qwen) is included in paid plans and the free trial, through providers that keep no data. There is no model to choose.
- **Offline Qwen** runs on your own computer, free for everyone. Goal mode needs METASPEQ AI.

## Get started

1. Download the installer from the [download page](https://ayudyog-10.github.io/spectrafind/).
2. Start SpectraFind and register with your work, university or personal e-mail address for a **30-day free trial**.
3. Follow the first steps in the [user manual](docs/USER_MANUAL.md), which is also built into the app (F1).

To continue after the trial, see [plans and prices](https://metaspeq.com/spectrafind).

## Help

- **Questions and support:** Help → Contact support in SpectraFind, or info@metaspeq.com
- **Prices and orders:** contact@metaspeq.com
- **Bugs and suggestions:** [open an issue](https://github.com/Ayudyog-10/spectrafind/issues/new/choose). Issues are public, so please leave
  out private data.
- **Security problems:** report them privately, as described in [SECURITY.md](SECURITY.md)

Pull requests from outside Ayudyog are not accepted; see [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

SpectraFind™ is a trademark and the intellectual property of **Ayudyog Private Limited**, Kolkata, India. All rights reserved.

- [EULA.txt](EULA.txt): using the application
- [LICENSE](LICENSE): the contents of this repository
- [NOTICE](NOTICE): open-source components, which keep their own licences
