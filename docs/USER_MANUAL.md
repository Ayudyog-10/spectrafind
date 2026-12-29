# SpectraFind™ 3.22 user manual

SpectraFind™ is a trademark of Ayudyog Private Limited, Kolkata, India. The same manual is built into the application (Help).

## Getting started

### Welcome to SpectraFind

SpectraFind takes you from raw spectra to a validated calibration model and routine predictions. It reads exports from all common NIR, IR and Raman instruments and any table, builds PLS and machine-learning models with sample-grouped validation, validates them to ICH Q2(R2) against criteria you lock in advance, and keeps an audit trail of what was done.

**How the window is organised**

- Sidebar, left: the AI assistant, the six workflow steps (Load data → Preprocess → Explore → Build model → Validate → Predict), the analysis tools, Help, the appearance switch and your licence status.
- Page header: the step number, the page title and a one-line purpose. Back and Next move along the workflow. The ? button opens the manual at the page you are on.
- Page body: settings on the left, plots and results on the right.

> **Tip:** Press F1 on any page to open its help.

### Installing and first start

**Windows 10 or 11 (64-bit)**

1. Download SpectraFind-Setup-Windows.exe from the download page.
2. Run it. If Windows SmartScreen says it protected your PC, choose More info → Run anyway.
3. Accept the licence agreement, choose the folder and whether you want a desktop shortcut.
4. Start SpectraFind from the Start menu.

**macOS 12 or later (Apple Silicon)**

1. Download SpectraFind-macOS.dmg and open it.
2. Drag SpectraFind onto the Applications folder.
3. Open SpectraFind from Applications. If macOS says Apple could not verify SpectraFind is free of malware, choose Done (not Move to Bin).
4. Open System Settings › Privacy & Security, scroll to Security and choose Open Anyway next to the SpectraFind message, confirm with your password, then choose Open Anyway again. This is needed once; after that SpectraFind starts normally. (On macOS 12–14 you can instead right-click SpectraFind and choose Open.)

**First start**

1. Read and accept the end user licence agreement.
2. Enter your name, organisation and e-mail address (Gmail, or your university or institute address for academic use), then the 6-digit code sent to that address.
3. Your 30-day trial starts at once. The sidebar shows the days left.

After registration SpectraFind works offline. It checks in with the licence server now and then when the computer is online.

### Licence, trial and renewal

- The trial is free for 30 days on one computer.
- Each licence runs on one computer. To move it, contact us (Help → Contact support).
- Renew or buy from inside SpectraFind: open the licence window when prompted, choose a plan and pay online (Razorpay: cards, UPI, net banking). The new expiry date applies as soon as payment is confirmed.
- You can also renew by e-mail; we reply with payment details.

**Academic licence**

Students and staff who register with a university or research-institute address (for example .ac.in, .edu, .res.in) can use SpectraFind free for teaching and non-commercial research, one project at a time.

1. Register with your institutional e-mail address. Your 30-day trial starts as usual.
2. Click “Free academic licence: apply” on the licence card in the sidebar (it appears in the last 30 days of a licence, so straight away during the trial), or choose “Apply for a free academic licence” when a licence has ended.
3. Enter your institution, supervisor or head of group, the project title, and 1, 3 or 6 months. The licence is extended at once.
4. For the next project, apply again in the last 30 days of the current one.

If you prefer not to apply per project, an academic yearly plan can be bought online from the licence window when it is offered.

> **Important:** Academic licences may not be used for commercial work, such as contract research, consultancy, or testing for a company. Reports carry “Academic licence – not for commercial use” on every page, and model files record the licence type. For commercial work, buy a standard plan.

> **Important:** Do not set the computer clock back. SpectraFind detects it and stops until the clock is right.

What SpectraFind sends for licensing, and nothing else: your name, organisation and e-mail, a one-way hash of the computer's identifier, the computer name, local and public IP address, the version and check-in dates. Your spectra and results never leave the computer.

### Quick start: your first model in ten minutes

1. Load data → Quick import → Files / ZIP…, and choose your spectra (any instrument format) together with a table of reference values, or one table with both. SpectraFind fills in the reference, spectrum and sample-ID columns.
2. Check the spectra plot. Set the Sample ID column if replicate scans share an ID: replicates are then kept together in test sets and cross-validation.
3. Preprocess: add steps, for example SNV and a Savitzky-Golay first derivative, and compare Before / After.
4. Explore: look at the PCA scores for outliers and groups.
5. Build model → PLS → Build PLS. Read RMSEC, RMSECV, RMSEP and R², and the predicted-vs-reference plot.
6. Save PLS model. That writes a .sfmodel file holding the model and the full preprocessing recipe.
7. Predict → Predict from files or a ZIP…, choose the .sfmodel file and new spectra.

> **Tip:** Or open the AI assistant, drop your data in, and type the goal. It runs the same steps and asks you to approve each one.

## Workflow

### 1  Load data

Bring in spectra and their reference values (the lab results you want to predict).

**Quick import (recommended)**

- Files / ZIP…: one or many files of any supported format, or ZIP archives of them.
- Folder…: every spectral file in a folder.
- Reference values are taken from numeric columns in the files. If there are none, SpectraFind asks for a reference table and matches rows by sample ID or file name.
- Spectra on different wavelength grids are interpolated onto one common grid. Nothing is extrapolated.

**Manual table**

For a CSV or Excel table, set Header available, then the column numbers (counting from 1) of the reference columns, the spectrum columns and, optionally, the sample-ID column.

**Sample ID**

Rows with the same sample ID are replicate scans of one sample. They are always kept together, so the test set and cross-validation never contain a scan of a sample whose other scans are in training. That gives honest error estimates. Use 0 for none.

> **Tip:** Data Table and Summary Stats tabs on the right let you check the import before going on.

### 1a  Data editor

The Data editor tab on the Load data page shows the loaded table as a spreadsheet. Change values, leave out samples or variables, add computed reference columns, and name groups of samples and variables for model building. Every change takes effect straight away: the spectra plot is redrawn, and every page after Load data uses the edited data.

**Editing and pasting**

- Double-click a cell or start typing to change it. Reference and spectral cells take numbers only. A decimal comma (1,25) is accepted. Text and empty values are refused, and the cell keeps its old value.
- Paste (Ctrl+V, or ⌘V on Mac) puts a block copied from Excel at the selected cell. Pasting never adds rows or columns: cells that fall outside the table are left out, and the status line says how many.
- Copy (Ctrl+C or ⌘C) copies the selection at full precision. Copy with headers in the right-click menu copies the column names too. The table shows 6 significant digits.
- Undo (Ctrl+Z or ⌘Z) and Redo (Ctrl+Y, or ⇧⌘Z on Mac) cover every change: edits, pastes, exclusions, sets, computed columns and sorting.

**Excluding samples and variables**

Select rows or columns (click a row number or column header, or select any cells in them), then choose Exclude samples or Exclude variables. Excluded rows and columns stay in the table, greyed out, and Include brings them back. They are left out of every model, and excluded spectra are drawn grey and dashed in the plot. Replicate scans are still grouped by sample ID in test sets and cross-validation. A saved model records which variables it uses, so it picks the same ones from new spectra.

**Sample sets and variable sets**

- New sample set… names the selected rows, for example calibration or test. On the Build model page, choose Sample set: test under Test set selection to use it as the test set. Other scans of a sample in the set go into the test set with it.
- New variable set… names a wavelength region. Choose it under Variables on the Build model page, and models use only those variables (minus any excluded ones).
- Select picks a set's rows or columns in the table. Delete removes the set, but not its data.

**Computed reference columns**

ƒ Computed… adds a reference column worked out from other columns, for example protein on a dry basis: [Protein] / [Dry matter] * 100. Put column names in square brackets, or use [#3] for column 3. Formulas use + - * / ^, brackets, and log (natural), log10, exp, sqrt, abs, min(a, b), max(a, b) and round(a, digits). They can use reference columns, metadata columns with numbers in them, and computed columns to their left, but not the sample ID or the spectra. The dialog lists the columns you can use and previews the first values.

- Computed columns are added after the loaded columns, so the column numbers on the Load data page stay the same. Their headers start with ƒ and are tinted green.
- Their cells cannot be typed into. They are worked out again whenever a value they use changes, and after Undo and Redo. A missing input, or a result such as the log of 0, leaves the cell empty.
- A computed column is a reference, so models predict it too, as the next Reference number. To model only the computed value, exclude the reference columns it was made from.
- Select a computed column and choose ƒ Computed… again to change its name or formula, or to remove it. Click one of its cells to see the formula in the status line.
- Computed columns belong to the loaded table: loading data again starts without them. A file for validating a model that predicts a computed column needs that column worked out in it too.

**Sorting and finding**

Sort by orders the rows by the sample ID, a reference or another metadata column. Numbers sort by value and empty cells go last. Rows keep their loaded number in the row header, so sets are not affected. Find (Ctrl+F or ⌘F) searches every cell. Press Enter or Next for the next match.

> **Important:** Changing the table rebuilds the working data from the raw values. If preprocessing was already applied, SpectraFind asks first. Apply the preprocessing again afterwards.

### 2  Preprocess

Preprocessing removes effects that are not chemistry: light scatter, baseline shifts, path-length differences and noise. Steps run in the order listed; drag to reorder.

| Method | Use it for |
|---|---|
| SNV (standard normal variate) | Scatter and path-length effects, per spectrum |
| MSC (multiplicative scatter correction) | Scatter, against the mean spectrum of the calibration set |
| Savitzky-Golay smoothing | Noise. Window must be odd and larger than the polynomial order |
| 1st / 2nd derivative | Baseline offset (1st) and slope (2nd); sharpens overlapping bands |
| AsLS baseline | Curved or drifting baselines (asymmetric least squares, per spectrum) |
| Detrend | A linear or quadratic trend across each spectrum |
| Mean centring | Usually applied automatically by PLS |
| Max / area / unit-vector normalisation | Intensity differences between spectra |
| PCA | Reduce to a few components before ANN, SVM or KNN |
| Wavelength selection | Keep only informative regions; cut noisy edges |

The exact recipe, with every setting and the reference spectrum for MSC, is saved inside the model and replayed when the model predicts. Nothing has to be repeated by hand.

> **Tip:** Typical NIR start: SNV, then Savitzky-Golay 1st derivative, window 11 to 17, order 2.

### 3  Explore

Look at the data before modelling: principal component analysis (PCA) scores show groups, trends and outliers; loadings show which wavelengths drive each component; MCR resolves pure-component profiles.

- A sample far from the others in the scores plot may be an outlier: check the lab value and the spectrum before removing it.
- Separate clusters may mean different products, instruments or seasons: one model may not fit all.

### 4  Build model

Choose a method tab (PLS, ANN, KNN, SVM, XGBoost, random forest, decision tree or linear regression), set its options, and build.

**How the data is split**

- Test data size: the fraction held out as an independent test set (for example 0.2 = 20 %).
- The split is made by sample, either at random or with the Kennard-Stone algorithm, which picks calibration samples that span the whole range. Replicates stay together.
- Cross-validation is grouped by sample as well.
- Build PLS 100% uses all data for the final model, after you have chosen settings on the split.

**Reading the results**

| Figure | Meaning |
|---|---|
| RMSEC | Error on the calibration samples (optimistic) |
| RMSECV | Cross-validation error: use it to choose the number of components |
| RMSEP | Error on the independent test set: the best estimate of routine performance |
| R² / Q² | Share of variance explained in calibration / in prediction |
| Bias | Mean of (predicted − reference); should be close to 0 |
| RPD | Standard deviation of the references divided by RMSEP; higher is better |

> **Tip:** Pick the fewest PLS components after which RMSECV stops falling clearly. Too many components fit noise and predict worse.

Save PLS model (or the method's Save button) writes a .sfmodel file: model, scaler, preprocessing recipe, wavelengths and the T²/Q outlier limits, in a safe format that cannot run code when opened.

### 5  Validate (ICH Q2(R2))

Validate a saved model against acceptance criteria that are written and locked before any result is seen. That is what ICH Q2(R2) and data-integrity rules expect.

1. Select model (.sfmodel)…: the model file to validate. Its SHA-256 fingerprint is recorded.
2. New protocol: tick the characteristics to test and enter the acceptance criteria. Or Open protocol… to reuse a saved one.
3. Enter Prepared by and press Lock protocol. From then on the criteria cannot change; the lock time, author and a fingerprint of the criteria go into the report.
4. Save data template… gives an Excel sheet with the right columns. Fill it with your validation measurements.
5. Run validation… and choose the filled table. Enter Run by.
6. Read the verdict (PASS / FAIL per criterion), then Save report PDF… and Save results (JSON)….

**Validation table columns**

| Column | Content |
|---|---|
| SampleID | Required. Same ID = replicate measurements of one sample |
| Reference | Reference (lab) value, for quantitative models |
| Type | sample, blank, placebo, interferent, positive or negative |
| Day, Analyst, Instrument | Conditions for intermediate precision |
| Robustness | Name of a deliberately varied condition; the nominal rows are left empty |
| ExpectedClass | Expected class, for identification models |
| Spectral columns | Last; the same number and order as the model's wavelengths |

**Characteristics**

- Specificity: placebo / blank predictions, share of samples inside the model, interferents.
- Range: slope and R² of predicted vs reference, and coverage of the reportable range.
- Accuracy: recovery overall and per level, RMSEP, bias t-test.
- Precision: repeatability RSD and intermediate-precision RSD.
- Quantitation limit (needs blank measurements) and robustness.
- Identification models: sensitivity and specificity.

> **Important:** A protocol locked for one model file cannot be used for another: SpectraFind checks the fingerprint.

### 6  Predict

1. Predict from files or a ZIP… (or Predict a folder…).
2. Choose the .sfmodel file, then the new spectra, from any supported instrument format.
3. Choose where to save the Excel results.

- Spectra on another wavelength grid are interpolated onto the model's grid; spectra that do not cover it are refused rather than extrapolated.
- Every spectrum is checked against the model's Hotelling T² and Q residual 95 % limits. Spectra outside are flagged by name, not silently reported.
- PLS models saved from this version carry a 90 % prediction interval (conformal, from the grouped cross-validation residuals; one score per sample, its worst spectrum). Each prediction gets Lower and Upper columns. The width is the same for every spectrum, and it holds only for spectra inside the model's limits. The model report gives the interval's coverage on the test set; with fewer than 9 calibration samples no interval is given.
- If the file holds reference values, bias, SEP and RMSEP are calculated on the spectra inside the model.
- The workbook has a Predictions sheet and a Report sheet.

Older .pkl and .joblib models still open after a warning: such files can run code when loaded and do not record the preprocessing.

### 6a  Calibration transfer to another instrument

Use a model built on one instrument (the primary) with spectra from another (the secondary), without rebuilding it. Measure 8 to 15 transfer samples that span the calibration range on both instruments; reference values are not needed.

1. Predict page › Calibration transfer…
2. Choose the model, then the transfer samples measured on the primary instrument, then the same samples measured on the secondary instrument.
3. Read the comparison. Save the recommended transfer and name both instruments.
4. Predict as usual: while a transfer is in use, the Predict page names it, and every report states it.

| Method | What it corrects | Notes |
|---|---|---|
| Slope/bias (SBC) | The predictions: y = a·ŷ + b | Simplest; enough when the instruments differ by a gain and an offset |
| Direct standardisation (DS) | The spectrum, one full matrix | Corrects any linear difference; needs more samples |
| Piecewise DS (PDS) | The spectrum, each channel from a small window | Handles wavelength shifts and band broadening with few samples |

- Samples are paired by the sample ID column in both files (replicate scans averaged, samples measured on one instrument only left out and listed); without IDs, by order, so both files must list the same samples in the same order.
- The comparison is leave-one-out: each sample's secondary spectrum is corrected by a transfer fitted without it and its prediction compared with the prediction from its primary spectrum. A transfer is recommended only if it cuts that error by at least 20 % compared with no correction.
- A transfer belongs to one exact model file (its SHA-256 is recorded). It is refused with any other model, and a .sftransfer file changed after saving is refused.
- The T²/Q check runs on the corrected spectra, so samples the transfer cannot bring into the model are flagged.
- The model's validation and prediction interval were measured on the primary instrument. Confirm the transfer with independent samples measured on the secondary instrument before relying on it (the Predict page compares predictions with reference values when the file has them).
- Available for regression models.

## Analysis tools

### Classification and identification

Build classifiers to identify materials or grade them: SIMCA, DD-SIMCA (identification), LDA, SVC, random forest, XGBoost, logistic regression and KNN.

- DD-SIMCA builds one model per class and decides for each spectrum whether it belongs to that class, so an unknown material is rejected rather than forced into the nearest class. It needs at least 5 spectra per class.
- Identification models can be validated on the Validate page with positive and negative samples.

### Cluster analysis

K-means and hierarchical clustering group spectra without reference values. Use it to find batches, suppliers or instrument differences.

### Model scores

Q², R²pred and leave-one-out cross-validation plots for the current model.

### Correlation plot

Absorbance at one wavelength against the reference values: a quick check that a band follows the property you want to predict.

### Statistical tests

t-tests, variance tests (F, Levene, Bartlett), normality tests and contingency analysis on an Excel table, for example to compare two methods or two instruments.

## Automation

### AI assistant

The assistant plans and runs an analysis for you with SpectraFind's own validated functions. You stay in control: every step that changes anything waits for your approval.

1. Choose a language model. METASPEQ AI is included in paid plans, with at least 10 million tokens a month, and needs no key. Offline Qwen runs on your own computer through Ollama, free for everyone: press Offline Qwen setup to check Ollama and download the model. SpectraFind suggests the largest Qwen that runs well on this computer: 8B with 16 GB of memory (or a GPU with 8 GB), 4B with 8 GB, otherwise 1.7B. For the most accurate answers, press Premium… to use METASPEQ AI Premium (models such as GPT-5) from prepaid credits.
2. Drop files, folders or ZIPs on the drop zone, or use Files / ZIP, Folder, or a Google Drive file link.
3. Type the goal, for example: build a moisture model and predict the new batch. Or press Run full analysis.
4. For each step that changes something, read the approval card, enter your name and Approve or Reject.

- The language model never receives your spectra, only summaries such as statistics and model figures.
- Tell it the material (for example corn protein). It looks up the preprocessing that published studies of that material used, in SpectraFind's literature knowledge base, names the studies, and builds that recipe next to the usual ones. Cross-validation decides; the literature is a starting point.
- METASPEQ AI: requests go through the METASPEQ licence server to OpenRouter, only to providers that keep no data and do not train on it. Each plan includes a monthly allowance of tokens; the assistant shows how much is used. Your conversation is not stored by METASPEQ, only the number of tokens used.
- Offline Qwen (Ollama): nothing leaves your computer. Qwen3 8B needs about 5 GB of disk and works best with 16 GB of memory; Qwen3 4B suits 8 GB. It is slower and makes more mistakes in long analyses.
- METASPEQ AI Premium: buy a credit pack in rupees (UPI or card, GST invoice) and choose a model. Each answer is charged at the model provider's own price and the assistant shows what it cost and the credits left. Premium does not use your plan's monthly allowance. Premium… shows about what a full analysis costs on each model (roughly INR 25–45 on GPT-5.5).
- Premium credit with your plan: a paid plan adds Premium credit worth part of its price (Monthly 20 %, Quarterly 30 %, Yearly 50 %). It is used before credit you bought and lasts until the end of that licence period; bought credit does not expire.
- METASPEQ AI Combo: routine steps (looking at the data, setting roles, building and comparing models) run on METASPEQ AI, or on offline Qwen if you tick that option, and your Premium model is asked only where judgement pays: choosing pipelines after the literature lookup, recovering after two failed steps, questions that ask why or which is best, and the final interpretation. A full analysis uses about 70 % less Premium credit than running it all on the Premium model. The chat says when the Premium model steps in, and the audit trail records which model answered each step. Choose it in Premium… (Use in Combo).
- Fewer tokens: SpectraFind sends the language model compact summaries (tables keyed once, no long arrays, never spectra), and in a long conversation it replaces the raw results of earlier requests by a short note. What the assistant said stays, and it can look the figures up again. This cut a measured session by about 40 %.
- Cheaper than a desktop AI subscription: those cost about INR 2,000 a month whether you use them or not, and still need a SpectraFind plan. With SpectraFind, everyday work uses the METASPEQ AI included in your plan at no extra cost, and you pay for Premium only on the analyses that need it.
- Every message, tool call and approval is written to a hash-chained audit trail (audit.jsonl) in the output folder.
- Free for everyone: offline Qwen (Ollama).

### Goal mode

In goal mode you say what you want to reach and approve one plan. The assistant then builds and compares the models on its own and reports whether the goal was met. It runs on METASPEQ AI, METASPEQ AI Premium and Combo (with METASPEQ AI for the routine steps), not on offline Qwen, which still makes too many mistakes in long analyses.

1. Untick Start the analysis when data is added, then add your spectra and reference values. (An earlier analysis of the same data shows its test results, and goal mode will warn you about that.)
2. Press Goal mode…, type the goal, for example: build a moisture model for wheat flour with RMSEP below 0.3, and save it. Choose the most tokens it may use.
3. Read the plan: the data, the sample-ID column, the batches, the models to compare, the target, and any line marked CHECK. Approve it, or reject it with a comment and the assistant proposes another.
4. Answer if the assistant asks something. End goal stops it at any time.
5. Read the result, the checks and the goal report (goal_report_*.pdf and .json) in the output folder.

- One approval covers the data roles, the listed models, a few extra ones if the plan says so, one use of the test set, and the goal report. Excluding spectra, saving, model reports and predictions still ask each time.
- One test set is locked before the first model is built, on the raw spectra, and is the same for all models. Preprocessing is fitted on the calibration samples only. The language model sees no test result until it has chosen a model on cross-validation, and it cannot build another after that. The test set still comes from the same samples you measured: confirm the model on new ones.
- New batches: when a column names the batch, day, instrument or condition of the samples, each batch is left out in turn after the choice of the model (in 10 groups when there are more than 10). The recipe and the number of components are fitted again without it, and its error is reported. This is often larger than RMSEP on the test set, whose samples come from batches the model has seen, and it is the better guide to daily use.
- SpectraFind warns when all samples come from one batch or condition, and when a column seems to name batches but the plan does not use it. It recognises such columns by their names (Batch, Lot, Date, Instrument, Humidity and similar).
- SpectraFind decides whether the target was met, not the language model. A target counts only if you typed the number.
- Fixed rules check the result: replicates kept together, size of the test set, number of components for the number of samples (ASTM E1655), test against cross-validation error, new batches, bias and excluded spectra.
- Figures and studies in the final answer that are not in SpectraFind's results are sent back once, and marked if they remain. This catches most invented figures, not every wrong sentence: read the report's tables.
- Goal mode builds PLS models for one reference value at a time.

> **Important:** A goal report is a record of model development, not a method validation. For ICH Q2(R2), lock a protocol on the Validate page.

### Research mode (LLM few-shot)

Research mode adds the LUMIR method (Xie et al., Analytica Chimica Acta 1382 (2026) 344857): the language model itself predicts classes, values or anomalies from a few labelled examples in the prompt. SpectraFind then compares its answers with SVM, KNN, random forest, PLS or one-class models trained on exactly the same examples. Use it for low-data feasibility studies and method research.

1. On the Assistant page tick Research mode. It is off every time SpectraFind starts.
2. Ask for a comparison, for example: compare an LLM few-shot classification of Grade with classical models.
3. Read the approval card: it says what will be sent. Approve to run.
4. Open research_fewshot_*.xlsx (comparison) and .json (prompts, replies, settings) in the output folder.

- Sent to the provider: PCA or PLS scores (a few numbers per spectrum, fitted on the training samples), the labels of the examples and the target column's name. Never spectra, sample names or file names. With Ollama nothing leaves the computer. METASPEQ AI counts research runs against the monthly allowance.
- Lower temperature for regression (0.1), around 0.3 for classification. Results vary between runs; the report gives mean and spread over the repeats, and counts answers the model failed to give.

> **Important:** Research mode results are not a calibration. They cannot be saved as a model, used to predict or validated under ICH Q2(R2), and are not for release decisions.

### Connect AI apps (MCP)

SpectraFind includes an optional Model Context Protocol server, so AI apps such as Claude Desktop, Cursor, VS Code (Copilot agent mode), Windsurf, LM Studio and Cline can drive it directly on your computer. It is included in paid plans, not in the trial.

1. Help → Help options → Connect an AI app…, choose the app and press Copy setup.
2. Paste the text where the message says (each app has an MCP settings file), merging it with any servers already listed, and save.
3. Restart the app if it asks. SpectraFind's tools appear in its tools list.

- It needs a valid paid licence on the computer.
- ChatGPT desktop connects only to MCP servers on the internet, so it cannot use this connection, which stays on your computer.
- The AI app can only read data from Documents, Desktop and Downloads unless you allow other folders with --allow.
- Most apps ask you before each tool call; every call is written to the audit trail with the app's name.
- Method validation is not available over MCP: a person locks protocols in the app.

## Compliance

### Data integrity and audit trail

- Model files carry their preprocessing recipe, so a prediction is reproducible years later.
- Validation protocols are locked with a SHA-256 fingerprint before results exist; reports show the fingerprint, the model file's fingerprint, who prepared and who ran the validation, and when.
- Assistant and MCP actions go to a hash-chained audit trail. Each record includes the previous record's hash, so any edit, deletion or reordering is detected.
- Reports carry a document ID, page numbers and signature blocks for review and approval.

SpectraFind supports, but does not by itself make you compliant with, 21 CFR Part 11 and EU GMP Annex 11. Qualify the installation, control access to the computer, and keep your SOPs for review and approval.

### 21 CFR Part 11 controls declaration

Edition 1, 27 December 2026. METASPEQ declares the technical controls below. Compliance with 21 CFR Part 11 is a property of a validated system used under procedures, not of software alone: SpectraFind is not declared 21 CFR Part 11 compliant. SpectraFind is a single-user desktop program without user accounts or electronic signatures, so in a regulated laboratory it is used as a hybrid system: electronic records (model files, protocols, reports, audit trail) with handwritten signatures on the printed reports, under your procedures.

| Clause | What SpectraFind does | What your organisation does |
|---|---|---|
| 11.10(a)  Validation of the system | Automated tests run on every release. The Validate tab supports method validation to ICH Q2(R2); that validates your method, not the software installation. | Validate the installation for its intended use (IQ/OQ, or a risk-based approach), and again after updates. |
| 11.10(b)  Accurate, complete copies for inspection | PDF reports with document ID, page numbers and the SHA-256 of the protocol, model file and data; Excel outputs; model files with a readable manifest; the audit trail as a readable file. | Archive the records an inspector may ask for, with the files they refer to. |
| 11.10(c)  Protection of records through the retention period | Model files are checked against their SHA-256 on opening and refused if changed; locked protocols carry a fingerprint that shows any later change; the assistant's audit trail is hash-chained, so edits, deletions and reordering are detected. Files live on your disk: SpectraFind cannot stop a person deleting them. | Keep records on controlled, backed-up storage with file-system permissions; define retention. |
| 11.10(d)  Limiting access to authorised individuals | Not provided in the program: SpectraFind has no user accounts. The licence binds it to one computer. | Control access through Windows accounts and the computer's location; one named user per account. |
| 11.10(e)  Secure, computer-generated, time-stamped audit trail | Partly: every assistant and Claude Desktop (MCP) request, tool call and approval is recorded with time, the name typed by the approver and their comment, in a hash-chained file. Actions done by hand in the tabs (loading, editing data, preprocessing, building and saving models) are not audit-trailed. | Record manual processing steps in controlled records (laboratory notebook or batch record), or perform them through the assistant. |
| 11.10(f)  Operational checks enforcing the sequence of steps | Validation results can only be calculated against a locked protocol; a model replays its own recorded preprocessing; predictions refuse spectra that do not cover the model's wavelength range and flag spectra outside the model (T² and Q). | Confirm these checks match your procedures. |
| 11.10(g)  Authority checks | Not provided: anyone who can use the program can use every function. The assistant asks for approval before each step that changes data or writes a file, but the approver is not authenticated. | Restrict who may use the computer, and who may approve, by procedure. |
| 11.10(h)  Device checks on the source of data | Reads instrument file formats directly and checks that each spectrum's wavelength axis matches the model. Spectra are not signed by the instrument (METASPEQ Studio's edge agent does this). | Take spectra from qualified instruments by a defined route; keep the original instrument files. |
| 11.10(i)  Training of developers, maintainers and users | Built-in help and user guide. | Train users and keep training records. |
| 11.10(j)  Written policies on accountability for signatures | Not applicable to the program (no electronic signatures). | A policy for the handwritten signatures on printed reports. |
| 11.10(k)  Control of system documentation | Help and release notes are versioned with each release. | Control the copies held under your quality system. |
| 11.30  Open systems | SpectraFind works offline. Network use: licence checks; the optional AI assistant (METASPEQ AI through the METASPEQ gateway with zero-retention routing, or offline Qwen that never leaves the computer). The assistant receives summaries, not spectra. | Decide whether the online assistant may be used with your data; offline Qwen keeps data on the computer. |
| 11.50  Signature manifestation (name, date and time, meaning) | Not provided electronically. Reports carry signature blocks for review and approval to be signed by hand. | Sign printed reports by hand, with date and meaning, per procedure. |
| 11.70  Signature/record linking | Not provided electronically. Each report carries a document ID and the fingerprints of protocol, model and data, so a signed paper copy can be tied to the exact electronic records. | Keep the signed paper copy with the document ID and fingerprints, and archive the electronic files they name. |
| 11.100  Uniqueness of electronic signatures | Not applicable (no electronic signatures). | Not applicable while signatures are handwritten. |
| 11.200  Electronic signature components and controls | Not applicable (no electronic signatures). | Not applicable while signatures are handwritten. |
| 11.300  Controls for identification codes and passwords | Not provided: SpectraFind has no passwords of its own. | Windows password and lockout policy for the computer. |

## Reference

### Supported file formats

| Format | Files |
|---|---|
| Tables | CSV, TSV, TXT, DAT, Excel (.xlsx, .xls), ODS; spectra in rows or columns |
| JCAMP-DX | .jdx, .dx, .jcm (including compressed data) |
| Thermo / GRAMS | .spc |
| Bruker OPUS | .0, .1, .2 … |
| Thermo OMNIC | .spa |
| ASD FieldSpec / LabSpec | .asd |
| Ocean Optics / Insight | .ProcSpec |
| MATLAB | .mat |
| Archives and folders | ZIP files and folders of any of the above |

Other vendors (FOSS, Metrohm, Viavi, PerkinElmer, Unscrambler and others): export CSV or JCAMP-DX from the instrument software. Wavelength (nm) and wavenumber (cm⁻¹) axes are both recognised.

### Keyboard shortcuts

| Key | Action |
|---|---|
| F1 | Help for the current page |
| Ctrl+F (⌘F on Mac) in Help | Search the manual and FAQs |
| Ctrl+Z / Ctrl+Y (⌘Z / ⇧⌘Z) in the Data editor | Undo / redo a change to the table |
| Ctrl+C / Ctrl+V (⌘C / ⌘V) in the Data editor | Copy the selection / paste a block from Excel |
| Enter in the assistant | Send the message |

### Appearance

Choose Light, Dark or System at the bottom of the sidebar. System follows your computer's setting. SpectraFind restarts to apply a change; save your work first. Plots and reports always use a white background, as they would be printed.

## Troubleshooting

### Troubleshooting

| Problem | What to do |
|---|---|
| A file is refused as an unsupported format | Export CSV or JCAMP-DX from the instrument software |
| Wavelengths not detected in a table | Use numbers (e.g. 1100, 1102 …) as the spectrum column headers |
| Predict refuses spectra | Their wavelength range does not cover the model's; measure the full range |
| Many spectra flagged outside the model | New material, instrument or conditions: add such samples to the calibration |
| The code e-mail does not arrive | Check spam; wait two minutes; request a new code |
| Licence says the clock was set back | Correct the date and time, then restart |
| Assistant: connection test fails | Check the key and model name; for Ollama, press Offline Qwen setup |
| METASPEQ AI: allowance used up | It renews on the 1st of the month; use offline Qwen meanwhile |
| Windows SmartScreen blocks the installer | More info → Run anyway |
| macOS: Apple could not verify SpectraFind | Done, then System Settings › Privacy & Security › Open Anyway (first time only) |

Still stuck? Help → Contact support. Copy diagnostics first and paste them in the e-mail: they contain the version and system details, no data.

## Frequently asked questions

### General

**Does SpectraFind work offline?**  
Yes. After registration all analysis runs on your computer without internet. It checks the licence when online; the optional AI assistant needs internet unless you use offline Qwen through Ollama.

**Which instruments are supported?**  
Any instrument that exports JCAMP-DX, SPC, OPUS, SPA, ASD, ProcSpec, MATLAB or a table. That covers Bruker, Thermo, ABB, Ocean Optics, ASD/Malvern Panalytical, Hamamatsu-based systems and most others; FOSS, Metrohm and Viavi software can export CSV or JCAMP-DX.

**Is it only for NIR?**  
No. Any spectral or multivariate data works: NIR, MIR/FTIR, Raman, UV-Vis, fluorescence, or any numeric table.

### Data

**Do my spectra leave my computer?**  
No. Licensing sends only your registration details and computer identifiers. The AI assistant sends summaries, never the spectra. Research mode, only if you switch it on and approve a run, also sends a few derived feature values (PCA/PLS scores) per spectrum.

**How do I remove an outlier or a bad wavelength region without deleting it?**  
Use the Data editor tab on the Load data page. Select the rows or columns and choose Exclude samples or Exclude variables. They stay in the table, greyed out, and models leave them out. Include, or Undo, brings them back.

**Can I model a value worked out from my reference columns, such as a dry-basis result?**  
Yes. In the Data editor choose ƒ Computed… and write a formula such as [Protein] / [Dry matter] * 100. The new column is a reference, so models predict it. Exclude the original columns if you want only the computed one.

**Why should I set a Sample ID column?**  
Replicate scans of one sample are nearly identical. If one replicate is in training and another in the test set, the error looks better than it really is. With sample IDs SpectraFind keeps replicates together.

**My spectra come from two instruments with different wavelength points. Can I combine them?**  
Yes. They are interpolated onto a common grid inside the range both cover. Check the scores plot for an instrument effect before building one model.

### Modelling

**How many PLS components should I use?**  
The fewest after which the cross-validation error (RMSECV) stops falling clearly. More components fit noise.

**Which preprocessing is best?**  
It depends on the sample. For diffuse-reflectance NIR, SNV or MSC followed by a Savitzky-Golay first derivative is a good start. Compare a few recipes on RMSECV, or let the assistant compare them.

**What is a .sfmodel file?**  
SpectraFind's model file. It holds the model, scaling, the full preprocessing recipe, the wavelengths and the outlier limits, in a safe format that cannot run code when opened.

**Can I open models from older versions?**  
Yes. .pkl and .joblib models open after a warning, because such files can run code and do not record their preprocessing.

### Validation

**Why must the protocol be locked before running?**  
ICH Q2(R2) and data-integrity rules require acceptance criteria to be fixed before results are seen. The lock records who, when and a fingerprint of the criteria, and the report shows them.

**Can I validate an identification (qualitative) model?**  
Yes: use Type positive and negative with ExpectedClass in the validation table; sensitivity and specificity are tested.

**Is SpectraFind 21 CFR Part 11 compliant?**  
No software is compliant by itself, and SpectraFind is not declared compliant. It provides some technical controls (locked protocols, fingerprints, an audit trail of assistant actions, report signature blocks) and has no user accounts or electronic signatures, so it is used as a hybrid system. Help > Compliance > 21 CFR Part 11 controls declaration lists, clause by clause, what SpectraFind does and what your procedures must cover.

### AI assistant

**Which AI providers can I use, and what does it cost?**  
Paid plans include METASPEQ AI, with at least 10 million tokens a month and nothing to set up. For the most accurate answers, METASPEQ AI Premium offers models such as GPT-5 from prepaid credits, charged at the model provider's own price: roughly INR 25–45 for a full analysis on GPT-5.5, or about INR 8–12 in METASPEQ AI Combo, which uses Premium only for the steps that need judgement. A desktop AI subscription costs about INR 2,000 a month. Paid plans also include Premium credit (Monthly 20 %, Quarterly 30 %, Yearly 50 % of the price). Everyone can use offline Qwen through Ollama, free and on your own computer.

**Where do the assistant's preprocessing suggestions come from?**  
From SpectraFind's literature knowledge base: each record is a published study with its material, preprocessing and feature method, and its citation. You can add your own records in Documents/SpectraFind/knowledge.json. Records without a source are refused.

**Can the assistant change my data without asking?**  
No. Every step that changes data, saves a file or predicts waits for your approval, and is recorded in the audit trail. In goal mode one approval covers the plan you were shown, including the data roles and the goal report; excluding spectra, saving, model reports and predictions still ask each time.

### Licence

**How do I renew or buy a licence?**  
From the licence window inside SpectraFind (online payment by card, UPI or net banking), or by e-mail.

**I have a new computer. Can I move my licence?**  
Yes. Contact support with your registered e-mail address; we release the old computer.

**Is SpectraFind free for students and universities?**  
Yes, for teaching and non-commercial research. Register with your university or institute e-mail address and apply for a free academic licence for each project (up to 6 months at a time) from the licence card in the sidebar. Reports are marked as academic, not for commercial use.

**My university address is not accepted as academic. What can I do?**  
Write to us from that address (Help → Contact support) with your institution's name. We can add your institution's domain on the licence server; no update to SpectraFind is needed.

**What happens when the trial ends?**  
SpectraFind asks you to renew. Your files (models, reports, predictions) stay on your computer and open again after renewal.

### Installation

**Does it run on Intel Macs or Linux?**  
The installers are for Windows 10/11 (64-bit) and Apple Silicon Macs (macOS 12 or later).
