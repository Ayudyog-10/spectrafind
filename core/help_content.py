"""SpectraFind user manual, FAQs and help text, used by the in-app Help centre and the PDF manual.

Each manual section: id, group, title, page (the app page it explains, for context help) and body, a list of
blocks: ("p", text), ("h", heading), ("steps", [..]), ("bullets", [..]), ("tip", text), ("warn", text),
("table", [[header..], [row..], ..]).
"""

from config.license_config import APP_VERSION

PRODUCT_URL = "https://ayudyog-10.github.io/spectrafind/"
RELEASES_URL = "https://github.com/Ayudyog-10/spectrafind/releases/latest"

MANUAL = [
    # ───────────────────────────── getting started ─────────────────────────────
    dict(id="welcome", group="Getting started", title="Welcome to SpectraFind", page=None, body=[
        ("p", "SpectraFind takes you from raw spectra to a validated calibration model and routine predictions. It "
              "reads exports from all common NIR, IR and Raman instruments and any table, builds PLS and machine-"
              "learning models with sample-grouped validation, validates them to ICH Q2(R2) against criteria you lock "
              "in advance, and keeps an audit trail of what was done."),
        ("h", "How the window is organised"),
        ("bullets", [
            "Sidebar, left: the AI assistant, the six workflow steps (Load data → Preprocess → Explore → Build model "
            "→ Validate → Predict), the analysis tools, Help, the appearance switch and your licence status.",
            "Page header: the step number, the page title and a one-line purpose. Back and Next move along the "
            "workflow. The ? button opens the manual at the page you are on.",
            "Page body: settings on the left, plots and results on the right.",
        ]),
        ("tip", "Press F1 on any page to open its help."),
    ]),
    dict(id="install", group="Getting started", title="Installing and first start", page=None, body=[
        ("h", "Windows 10 or 11 (64-bit)"),
        ("steps", [
            "Download SpectraFind-Setup-Windows.exe from the download page.",
            "Run it. If Windows SmartScreen says it protected your PC, choose More info → Run anyway.",
            "Accept the licence agreement, choose the folder and whether you want a desktop shortcut.",
            "Start SpectraFind from the Start menu.",
        ]),
        ("h", "macOS 12 or later (Apple Silicon)"),
        ("steps", [
            "Download SpectraFind-macOS.dmg and open it.",
            "Drag SpectraFind onto the Applications folder.",
            "Open SpectraFind from Applications. If macOS says Apple could not verify SpectraFind is free of malware, "
            "choose Done (not Move to Bin).",
            "Open System Settings › Privacy & Security, scroll to Security and choose Open Anyway next to the "
            "SpectraFind message, confirm with your password, then choose Open Anyway again. This is needed once; "
            "after that SpectraFind starts normally. (On macOS 12–14 you can instead right-click SpectraFind and "
            "choose Open.)",
        ]),
        ("h", "First start"),
        ("steps", [
            "Read and accept the end user licence agreement.",
            "Enter your name, organisation and e-mail address (Gmail, or your university or institute address "
            "for academic use), then the 6-digit code sent to that address.",
            "Your 30-day trial starts at once. The sidebar shows the days left.",
        ]),
        ("p", "After registration SpectraFind works offline. It checks in with the licence server now and then when "
              "the computer is online."),
    ]),
    dict(id="licence", group="Getting started", title="Licence, trial and renewal", page=None, body=[
        ("bullets", [
            "The trial is free for 30 days on one computer.",
            "Each licence runs on one computer. To move it, contact us (Help → Contact support).",
            "Renew or buy from inside SpectraFind: open the licence window when prompted, choose a plan and pay "
            "online (Razorpay: cards, UPI, net banking). The new expiry date applies as soon as payment is "
            "confirmed.",
            "You can also renew by e-mail; we reply with payment details.",
        ]),
        ("h", "Academic licence"),
        ("p", "Students and staff who register with a university or research-institute address (for example "
              ".ac.in, .edu, .res.in) can use SpectraFind free for teaching and non-commercial research, one "
              "project at a time."),
        ("steps", [
            "Register with your institutional e-mail address. Your 30-day trial starts as usual.",
            "Click \u201cFree academic licence: apply\u201d on the licence card in the sidebar (it appears in the "
            "last 30 days of a licence, so straight away during the trial), or choose \u201cApply for a free "
            "academic licence\u201d when a licence has ended.",
            "Enter your institution, supervisor or head of group, the project title, and 1, 3 or 6 months. The "
            "licence is extended at once.",
            "For the next project, apply again in the last 30 days of the current one.",
        ]),
        ("p", "If you prefer not to apply per project, an academic yearly plan can be bought online from the "
              "licence window when it is offered."),
        ("warn", "Academic licences may not be used for commercial work, such as contract research, consultancy, or "
                 "testing for a company. Reports carry \u201cAcademic licence \u2013 not for commercial use\u201d "
                 "on every page, and model files record the licence type. For commercial work, buy a standard plan."),
        ("warn", "Do not set the computer clock back. SpectraFind detects it and stops until the clock is right."),
        ("p", "What SpectraFind sends for licensing, and nothing else: your name, organisation and e-mail, a one-way "
              "hash of the computer's identifier, the computer name, local and public IP address, the version and "
              "check-in dates. Your spectra and results never leave the computer."),
    ]),
    dict(id="quickstart", group="Getting started", title="Quick start: your first model in ten minutes", page=None, body=[
        ("steps", [
            "Load data → Quick import → Files / ZIP…, and choose your spectra (any instrument format) together with "
            "a table of reference values, or one table with both. SpectraFind fills in the reference, spectrum and "
            "sample-ID columns.",
            "Check the spectra plot. Set the Sample ID column if replicate scans share an ID: replicates are then kept "
            "together in test sets and cross-validation.",
            "Preprocess: add steps, for example SNV and a Savitzky-Golay first derivative, and compare Before / After.",
            "Explore: look at the PCA scores for outliers and groups.",
            "Build model → PLS → Build PLS. Read RMSEC, RMSECV, RMSEP and R², and the predicted-vs-reference plot.",
            "Save PLS model. That writes a .sfmodel file holding the model and the full preprocessing recipe.",
            "Predict → Predict from files or a ZIP…, choose the .sfmodel file and new spectra.",
        ]),
        ("tip", "Or open the AI assistant, drop your data in, and type the goal. It runs the same steps and asks you "
                "to approve each one."),
    ]),

    # ───────────────────────────── workflow ─────────────────────────────
    dict(id="load", group="Workflow", title="1  Load data", page="tab_load_data", body=[
        ("p", "Bring in spectra and their reference values (the lab results you want to predict)."),
        ("h", "Quick import (recommended)"),
        ("bullets", [
            "Files / ZIP…: one or many files of any supported format, or ZIP archives of them.",
            "Folder…: every spectral file in a folder.",
            "Reference values are taken from numeric columns in the files. If there are none, SpectraFind asks for a "
            "reference table and matches rows by sample ID or file name.",
            "Spectra on different wavelength grids are interpolated onto one common grid. Nothing is extrapolated.",
        ]),
        ("h", "Manual table"),
        ("p", "For a CSV or Excel table, set Header available, then the column numbers (counting from 1) of the "
              "reference columns, the spectrum columns and, optionally, the sample-ID column."),
        ("h", "Sample ID"),
        ("p", "Rows with the same sample ID are replicate scans of one sample. They are always kept together, so the "
              "test set and cross-validation never contain a scan of a sample whose other scans are in training. That "
              "gives honest error estimates. Use 0 for none."),
        ("tip", "Data Table and Summary Stats tabs on the right let you check the import before going on."),
    ]),
    dict(id="data_editor", group="Workflow", title="1a  Data editor", page="tab_load_data", body=[
        ("p", "The Data editor tab on the Load data page shows the loaded table as a spreadsheet. Change values, "
              "leave out samples or variables, add computed reference columns, and name groups of samples and "
              "variables for model building. Every change takes "
              "effect straight away: the spectra plot is redrawn, and every page after Load data uses the edited "
              "data."),
        ("h", "Editing and pasting"),
        ("bullets", [
            "Double-click a cell or start typing to change it. Reference and spectral cells take numbers only. A "
            "decimal comma (1,25) is accepted. Text and empty values are refused, and the cell keeps its old value.",
            "Paste (Ctrl+V, or ⌘V on Mac) puts a block copied from Excel at the selected cell. Pasting never adds "
            "rows or columns: cells that fall outside the table are left out, and the status line says how many.",
            "Copy (Ctrl+C or ⌘C) copies the selection at full precision. Copy with headers in the right-click menu "
            "copies the column names too. The table shows 6 significant digits.",
            "Undo (Ctrl+Z or ⌘Z) and Redo (Ctrl+Y, or ⇧⌘Z on Mac) cover every change: edits, pastes, exclusions, sets, "
            "computed columns and sorting.",
        ]),
        ("h", "Excluding samples and variables"),
        ("p", "Select rows or columns (click a row number or column header, or select any cells in them), then choose "
              "Exclude samples or Exclude variables. Excluded rows and columns stay in the table, greyed out, and "
              "Include brings them back. They are left out of every model, and excluded spectra are drawn grey and "
              "dashed in the plot. Replicate scans are still grouped by sample ID in test sets and cross-validation. "
              "A saved model records which variables it uses, so it picks the same ones from new spectra."),
        ("h", "Sample sets and variable sets"),
        ("bullets", [
            "New sample set… names the selected rows, for example calibration or test. On the Build model page, "
            "choose Sample set: test under Test set selection to use it as the test set. Other scans of a sample in "
            "the set go into the test set with it.",
            "New variable set… names a wavelength region. Choose it under Variables on the Build model page, and models "
            "use only those variables (minus any excluded ones).",
            "Select picks a set's rows or columns in the table. Delete removes the set, but not its data.",
        ]),
        ("h", "Computed reference columns"),
        ("p", "ƒ Computed… adds a reference column worked out from other columns, for example protein on a dry "
              "basis: [Protein] / [Dry matter] * 100. Put column names in square brackets, or use [#3] for column 3. "
              "Formulas use + - * / ^, brackets, and log (natural), log10, exp, sqrt, abs, min(a, b), max(a, b) and "
              "round(a, digits). They can use reference columns, metadata columns with numbers in them, and computed "
              "columns to their left, but not the sample ID or the spectra. The dialog lists the columns you can use "
              "and previews the first values."),
        ("bullets", [
            "Computed columns are added after the loaded columns, so the column numbers on the Load data page stay "
            "the same. Their headers start with ƒ and are tinted green.",
            "Their cells cannot be typed into. They are worked out again whenever a value they use changes, and after "
            "Undo and Redo. A missing input, or a result such as the log of 0, leaves the cell empty.",
            "A computed column is a reference, so models predict it too, as the next Reference number. To model only "
            "the computed value, exclude the reference columns it was made from.",
            "Select a computed column and choose ƒ Computed… again to change its name or formula, or to remove "
            "it. Click one of its cells to see the formula in the status line.",
            "Computed columns belong to the loaded table: loading data again starts without them. A file for "
            "validating a model that predicts a computed column needs that column worked out in it too.",
        ]),
        ("h", "Sorting and finding"),
        ("p", "Sort by orders the rows by the sample ID, a reference or another metadata column. Numbers sort by value "
              "and empty cells go last. Rows keep their loaded number in the row header, so sets are not affected. "
              "Find (Ctrl+F or ⌘F) searches every cell. Press Enter or Next for the next match."),
        ("warn", "Changing the table rebuilds the working data from the raw values. If preprocessing was already "
                 "applied, SpectraFind asks first. Apply the preprocessing again afterwards."),
    ]),
    dict(id="preprocess", group="Workflow", title="2  Preprocess", page="tab_preprocessing", body=[
        ("p", "Preprocessing removes effects that are not chemistry: light scatter, baseline shifts, path-length "
              "differences and noise. Steps run in the order listed; drag to reorder."),
        ("table", [["Method", "Use it for"],
                   ["SNV (standard normal variate)", "Scatter and path-length effects, per spectrum"],
                   ["MSC (multiplicative scatter correction)", "Scatter, against the mean spectrum of the calibration set"],
                   ["Savitzky-Golay smoothing", "Noise. Window must be odd and larger than the polynomial order"],
                   ["1st / 2nd derivative", "Baseline offset (1st) and slope (2nd); sharpens overlapping bands"],
                   ["Mean centring", "Usually applied automatically by PLS"],
                   ["Max / area / unit-vector normalisation", "Intensity differences between spectra"],
                   ["PCA", "Reduce to a few components before ANN, SVM or KNN"],
                   ["Wavelength selection", "Keep only informative regions; cut noisy edges"]]),
        ("p", "The exact recipe, with every setting and the reference spectrum for MSC, is saved inside the model "
              "and replayed when the model predicts. Nothing has to be repeated by hand."),
        ("tip", "Typical NIR start: SNV, then Savitzky-Golay 1st derivative, window 11 to 17, order 2."),
    ]),
    dict(id="explore", group="Workflow", title="3  Explore", page="tab_Explorative_Methods", body=[
        ("p", "Look at the data before modelling: principal component analysis (PCA) scores show groups, trends and "
              "outliers; loadings show which wavelengths drive each component; MCR resolves pure-component profiles."),
        ("bullets", [
            "A sample far from the others in the scores plot may be an outlier: check the lab value and the spectrum "
            "before removing it.",
            "Separate clusters may mean different products, instruments or seasons: one model may not fit all.",
        ]),
    ]),
    dict(id="model", group="Workflow", title="4  Build model", page="tab_model_page", body=[
        ("p", "Choose a method tab (PLS, ANN, KNN, SVM, XGBoost, random forest, decision tree or linear regression), "
              "set its options, and build."),
        ("h", "How the data is split"),
        ("bullets", [
            "Test data size: the fraction held out as an independent test set (for example 0.2 = 20 %).",
            "The split is made by sample, either at random or with the Kennard-Stone algorithm, which picks "
            "calibration samples that span the whole range. Replicates stay together.",
            "Cross-validation is grouped by sample as well.",
            "Build PLS 100% uses all data for the final model, after you have chosen settings on the split.",
        ]),
        ("h", "Reading the results"),
        ("table", [["Figure", "Meaning"],
                   ["RMSEC", "Error on the calibration samples (optimistic)"],
                   ["RMSECV", "Cross-validation error: use it to choose the number of components"],
                   ["RMSEP", "Error on the independent test set: the best estimate of routine performance"],
                   ["R² / Q²", "Share of variance explained in calibration / in prediction"],
                   ["Bias", "Mean of (predicted − reference); should be close to 0"],
                   ["RPD", "Standard deviation of the references divided by RMSEP; higher is better"]]),
        ("tip", "Pick the fewest PLS components after which RMSECV stops falling clearly. Too many components fit "
                "noise and predict worse."),
        ("p", "Save PLS model (or the method's Save button) writes a .sfmodel file: model, scaler, preprocessing "
              "recipe, wavelengths and the T²/Q outlier limits, in a safe format that cannot run code when opened."),
    ]),
    dict(id="validate", group="Workflow", title="5  Validate (ICH Q2(R2))", page="tab_validation", body=[
        ("p", "Validate a saved model against acceptance criteria that are written and locked before any result is "
              "seen. That is what ICH Q2(R2) and data-integrity rules expect."),
        ("steps", [
            "Select model (.sfmodel)…: the model file to validate. Its SHA-256 fingerprint is recorded.",
            "New protocol: tick the characteristics to test and enter the acceptance criteria. Or Open protocol… to "
            "reuse a saved one.",
            "Enter Prepared by and press Lock protocol. From then on the criteria cannot change; the lock time, "
            "author and a fingerprint of the criteria go into the report.",
            "Save data template… gives an Excel sheet with the right columns. Fill it with your validation "
            "measurements.",
            "Run validation… and choose the filled table. Enter Run by.",
            "Read the verdict (PASS / FAIL per criterion), then Save report PDF… and Save results (JSON)….",
        ]),
        ("h", "Validation table columns"),
        ("table", [["Column", "Content"],
                   ["SampleID", "Required. Same ID = replicate measurements of one sample"],
                   ["Reference", "Reference (lab) value, for quantitative models"],
                   ["Type", "sample, blank, placebo, interferent, positive or negative"],
                   ["Day, Analyst, Instrument", "Conditions for intermediate precision"],
                   ["Robustness", "Name of a deliberately varied condition; the nominal rows are left empty"],
                   ["ExpectedClass", "Expected class, for identification models"],
                   ["Spectral columns", "Last; the same number and order as the model's wavelengths"]]),
        ("h", "Characteristics"),
        ("bullets", [
            "Specificity: placebo / blank predictions, share of samples inside the model, interferents.",
            "Range: slope and R² of predicted vs reference, and coverage of the reportable range.",
            "Accuracy: recovery overall and per level, RMSEP, bias t-test.",
            "Precision: repeatability RSD and intermediate-precision RSD.",
            "Quantitation limit (needs blank measurements) and robustness.",
            "Identification models: sensitivity and specificity.",
        ]),
        ("warn", "A protocol locked for one model file cannot be used for another: SpectraFind checks the fingerprint."),
    ]),
    dict(id="predict", group="Workflow", title="6  Predict", page="tab_predict", body=[
        ("steps", [
            "Predict from files or a ZIP… (or Predict a folder…).",
            "Choose the .sfmodel file, then the new spectra, from any supported instrument format.",
            "Choose where to save the Excel results.",
        ]),
        ("bullets", [
            "Spectra on another wavelength grid are interpolated onto the model's grid; spectra that do not cover it "
            "are refused rather than extrapolated.",
            "Every spectrum is checked against the model's Hotelling T² and Q residual 95 % limits. Spectra outside are "
            "flagged by name, not silently reported.",
            "If the file holds reference values, bias, SEP and RMSEP are calculated on the spectra inside the model.",
            "The workbook has a Predictions sheet and a Report sheet.",
        ]),
        ("p", "Older .pkl and .joblib models still open after a warning: such files can run code when loaded and do "
              "not record the preprocessing."),
    ]),

    # ───────────────────────────── tools ─────────────────────────────
    dict(id="classification", group="Analysis tools", title="Classification and identification", page="tab_classification", body=[
        ("p", "Build classifiers to identify materials or grade them: SIMCA, DD-SIMCA (identification), LDA, SVC, "
              "random forest, XGBoost, logistic regression and KNN."),
        ("bullets", [
            "DD-SIMCA builds one model per class and decides for each spectrum whether it belongs to that class, so an "
            "unknown material is rejected rather than forced into the nearest class. It needs at least 5 spectra per "
            "class.",
            "Identification models can be validated on the Validate page with positive and negative samples.",
        ]),
    ]),
    dict(id="cluster", group="Analysis tools", title="Cluster analysis", page="cluster_analysis_tab", body=[
        ("p", "K-means and hierarchical clustering group spectra without reference values. Use it to find batches, "
              "suppliers or instrument differences."),
    ]),
    dict(id="scores", group="Analysis tools", title="Model scores", page="tab_data_visualization", body=[
        ("p", "Q², R²pred and leave-one-out cross-validation plots for the current model."),
    ]),
    dict(id="corr", group="Analysis tools", title="Correlation plot", page="linear_graph_tab", body=[
        ("p", "Absorbance at one wavelength against the reference values: a quick check that a band follows the "
              "property you want to predict."),
    ]),
    dict(id="stats", group="Analysis tools", title="Statistical tests", page="tab_statistical_test", body=[
        ("p", "t-tests, variance tests (F, Levene, Bartlett), normality tests and contingency analysis on an Excel "
              "table, for example to compare two methods or two instruments."),
    ]),

    # ───────────────────────────── automation ─────────────────────────────
    dict(id="assistant", group="Automation", title="AI assistant", page="tab_assistant", body=[
        ("p", "The assistant plans and runs an analysis for you with SpectraFind's own validated functions. You stay "
              "in control: every step that changes anything waits for your approval."),
        ("steps", [
            "Choose a provider: Claude, ChatGPT, Gemini, DeepSeek, Groq, OpenRouter, or Ollama on your own computer "
            "(no key, fully offline). Paste your API key and press Test connection.",
            "Drop files, folders or ZIPs on the drop zone, or use Files / ZIP, Folder, or a Google Drive file link.",
            "Type the goal, for example: build a moisture model and predict the new batch. Or press Run full analysis.",
            "For each step that changes something, read the approval card, enter your name and Approve or Reject.",
        ]),
        ("bullets", [
            "The language model never receives your spectra, only summaries such as statistics and model figures.",
            "Your API key is stored in the operating system's keychain, never in a file.",
            "Every message, tool call and approval is written to a hash-chained audit trail (audit.jsonl) in the "
            "output folder.",
            "Free options: Gemini and Groq have free tiers; Ollama is free and offline.",
        ]),
    ]),
    dict(id="mcp", group="Automation", title="Claude Desktop (MCP)", page=None, body=[
        ("p", "SpectraFind includes an optional Model Context Protocol server, so Claude Desktop can drive it "
              "directly on your computer."),
        ("steps", [
            "In Claude Desktop: Settings → Developer → Edit Config.",
            "Add a server named spectrafind whose command is the SpectraFind program and whose argument is --mcp "
            "(Help → Help options → Copy Claude Desktop setup puts the exact text on the clipboard).",
            "Restart Claude Desktop. SpectraFind's tools appear under the tools icon.",
        ]),
        ("bullets", [
            "It needs a valid licence on the computer.",
            "Claude can only read data from Documents, Desktop and Downloads unless you allow other folders with "
            "--allow.",
            "Claude Desktop asks you before each tool call; every call is written to the audit trail.",
            "Method validation is not available over MCP: a person locks protocols in the app.",
        ]),
    ]),

    # ───────────────────────────── compliance ─────────────────────────────
    dict(id="integrity", group="Compliance", title="Data integrity and audit trail", page=None, body=[
        ("bullets", [
            "Model files carry their preprocessing recipe, so a prediction is reproducible years later.",
            "Validation protocols are locked with a SHA-256 fingerprint before results exist; reports show the "
            "fingerprint, the model file's fingerprint, who prepared and who ran the validation, and when.",
            "Assistant and MCP actions go to a hash-chained audit trail. Each record includes the previous record's "
            "hash, so any edit, deletion or reordering is detected.",
            "Reports carry a document ID, page numbers and signature blocks for review and approval.",
        ]),
        ("p", "SpectraFind supports, but does not by itself make you compliant with, 21 CFR Part 11 and EU GMP Annex "
              "11. Qualify the installation, control access to the computer, and keep your SOPs for review and "
              "approval."),
    ]),

    # ───────────────────────────── reference ─────────────────────────────
    dict(id="formats", group="Reference", title="Supported file formats", page=None, body=[
        ("table", [["Format", "Files"],
                   ["Tables", "CSV, TSV, TXT, DAT, Excel (.xlsx, .xls), ODS; spectra in rows or columns"],
                   ["JCAMP-DX", ".jdx, .dx, .jcm (including compressed data)"],
                   ["Thermo / GRAMS", ".spc"],
                   ["Bruker OPUS", ".0, .1, .2 …"],
                   ["Thermo OMNIC", ".spa"],
                   ["ASD FieldSpec / LabSpec", ".asd"],
                   ["Ocean Optics / Insight", ".ProcSpec"],
                   ["MATLAB", ".mat"],
                   ["Archives and folders", "ZIP files and folders of any of the above"]]),
        ("p", "Other vendors (FOSS, Metrohm, Viavi, PerkinElmer, Unscrambler and others): export CSV or JCAMP-DX from "
              "the instrument software. Wavelength (nm) and wavenumber (cm⁻¹) axes are both recognised."),
    ]),
    dict(id="shortcuts", group="Reference", title="Keyboard shortcuts", page=None, body=[
        ("table", [["Key", "Action"],
                   ["F1", "Help for the current page"],
                   ["Ctrl+F (⌘F on Mac) in Help", "Search the manual and FAQs"],
                   ["Ctrl+Z / Ctrl+Y (⌘Z / ⇧⌘Z) in the Data editor", "Undo / redo a change to the table"],
                   ["Ctrl+C / Ctrl+V (⌘C / ⌘V) in the Data editor", "Copy the selection / paste a block from Excel"],
                   ["Enter in the assistant", "Send the message"]]),
    ]),
    dict(id="appearance", group="Reference", title="Appearance", page=None, body=[
        ("p", "Choose Light, Dark or System at the bottom of the sidebar. System follows your computer's setting. "
              "SpectraFind restarts to apply a change; save your work first. Plots and reports always use a white "
              "background, as they would be printed."),
    ]),
    dict(id="troubleshooting", group="Troubleshooting", title="Troubleshooting", page=None, body=[
        ("table", [["Problem", "What to do"],
                   ["A file is refused as an unsupported format", "Export CSV or JCAMP-DX from the instrument software"],
                   ["Wavelengths not detected in a table", "Use numbers (e.g. 1100, 1102 …) as the spectrum column headers"],
                   ["Predict refuses spectra", "Their wavelength range does not cover the model's; measure the full range"],
                   ["Many spectra flagged outside the model", "New material, instrument or conditions: add such samples to the calibration"],
                   ["The code e-mail does not arrive", "Check spam; wait two minutes; request a new code"],
                   ["Licence says the clock was set back", "Correct the date and time, then restart"],
                   ["Assistant: connection test fails", "Check the key and model name; for Ollama, start Ollama first"],
                   ["Windows SmartScreen blocks the installer", "More info → Run anyway"],
                   ["macOS: Apple could not verify SpectraFind", "Done, then System Settings › Privacy & Security › Open Anyway (first time only)"]]),
        ("p", "Still stuck? Help → Contact support. Copy diagnostics first and paste them in the e-mail: they contain "
              "the version and system details, no data."),
    ]),
]

FAQ = [
    ("General", "Does SpectraFind work offline?",
     "Yes. After registration all analysis runs on your computer without internet. It checks the licence when online; "
     "the optional AI assistant needs internet unless you use Ollama."),
    ("General", "Which instruments are supported?",
     "Any instrument that exports JCAMP-DX, SPC, OPUS, SPA, ASD, ProcSpec, MATLAB or a table. That covers Bruker, "
     "Thermo, ABB, Ocean Optics, ASD/Malvern Panalytical, Hamamatsu-based systems and most others; FOSS, Metrohm and "
     "Viavi software can export CSV or JCAMP-DX."),
    ("General", "Is it only for NIR?",
     "No. Any spectral or multivariate data works: NIR, MIR/FTIR, Raman, UV-Vis, fluorescence, or any numeric table."),
    ("Data", "Do my spectra leave my computer?",
     "No. Licensing sends only your registration details and computer identifiers. The AI assistant sends summaries, "
     "never the spectra."),
    ("Data", "How do I remove an outlier or a bad wavelength region without deleting it?",
     "Use the Data editor tab on the Load data page. Select the rows or columns and choose Exclude samples or Exclude "
     "variables. They stay in the table, greyed out, and models leave them out. Include, or Undo, brings them back."),
    ("Data", "Can I model a value worked out from my reference columns, such as a dry-basis result?",
     "Yes. In the Data editor choose ƒ Computed… and write a formula such as [Protein] / [Dry matter] * 100. The "
     "new column is a reference, so models predict it. Exclude the original columns if you want only the computed one."),
    ("Data", "Why should I set a Sample ID column?",
     "Replicate scans of one sample are nearly identical. If one replicate is in training and another in the test set, "
     "the error looks better than it really is. With sample IDs SpectraFind keeps replicates together."),
    ("Data", "My spectra come from two instruments with different wavelength points. Can I combine them?",
     "Yes. They are interpolated onto a common grid inside the range both cover. Check the scores plot for an "
     "instrument effect before building one model."),
    ("Modelling", "How many PLS components should I use?",
     "The fewest after which the cross-validation error (RMSECV) stops falling clearly. More components fit noise."),
    ("Modelling", "Which preprocessing is best?",
     "It depends on the sample. For diffuse-reflectance NIR, SNV or MSC followed by a Savitzky-Golay first derivative "
     "is a good start. Compare a few recipes on RMSECV, or let the assistant compare them."),
    ("Modelling", "What is a .sfmodel file?",
     "SpectraFind's model file. It holds the model, scaling, the full preprocessing recipe, the wavelengths and the "
     "outlier limits, in a safe format that cannot run code when opened."),
    ("Modelling", "Can I open models from older versions?",
     "Yes. .pkl and .joblib models open after a warning, because such files can run code and do not record their "
     "preprocessing."),
    ("Validation", "Why must the protocol be locked before running?",
     "ICH Q2(R2) and data-integrity rules require acceptance criteria to be fixed before results are seen. The lock "
     "records who, when and a fingerprint of the criteria, and the report shows them."),
    ("Validation", "Can I validate an identification (qualitative) model?",
     "Yes: use Type positive and negative with ExpectedClass in the validation table; sensitivity and specificity are "
     "tested."),
    ("Validation", "Is SpectraFind 21 CFR Part 11 compliant?",
     "It provides the technical controls: locked protocols, fingerprints, audit trail, signed report blocks. "
     "Compliance also needs your procedures, access control and qualification of the installation."),
    ("AI assistant", "Which AI providers can I use, and what does it cost?",
     "Claude, ChatGPT, Gemini, DeepSeek, Groq, OpenRouter, any OpenAI-compatible service, or Ollama. You use your own "
     "key and pay the provider directly; Gemini and Groq have free tiers and Ollama is free and offline."),
    ("AI assistant", "Can the assistant change my data without asking?",
     "No. Every step that changes data, saves a file or predicts waits for your approval, and is recorded in the "
     "audit trail."),
    ("Licence", "How do I renew or buy a licence?",
     "From the licence window inside SpectraFind (online payment by card, UPI or net banking), or by e-mail."),
    ("Licence", "I have a new computer. Can I move my licence?",
     "Yes. Contact support with your registered e-mail address; we release the old computer."),
    ("Licence", "Is SpectraFind free for students and universities?",
     "Yes, for teaching and non-commercial research. Register with your university or institute e-mail address and "
     "apply for a free academic licence for each project (up to 6 months at a time) from the licence card in the "
     "sidebar. Reports are marked as academic, not for commercial use."),
    ("Licence", "My university address is not accepted as academic. What can I do?",
     "Write to us from that address (Help → Contact support) with your institution's name. We can add your "
     "institution's domain on the licence server; no update to SpectraFind is needed."),
    ("Licence", "What happens when the trial ends?",
     "SpectraFind asks you to renew. Your files (models, reports, predictions) stay on your computer and open again "
     "after renewal."),
    ("Installation", "Does it run on Intel Macs or Linux?",
     "The installers are for Windows 10/11 (64-bit) and Apple Silicon Macs (macOS 12 or later)."),
]

SUPPORT_TOPICS = ["Installation", "Licence or payment", "Importing data", "Modelling", "Validation",
                  "AI assistant", "Bug report", "Feature request"]


def page_section(page_attr):
    """Manual section id for an app page attribute name, or None."""
    for s in MANUAL:
        if s["page"] == page_attr:
            return s["id"]
    return None


def block_text(block):
    kind, val = block
    if kind == "table":
        return "\n".join(" | ".join(r) for r in val)
    if isinstance(val, list):
        return "\n".join(val)
    return val


def search(query, limit=30):
    """Ranked hits over manual sections and FAQs: list of (score, kind, id_or_index, title, snippet)."""
    words = [w for w in query.lower().split() if len(w) > 1]
    if not words:
        return []
    hits = []
    for s in MANUAL:
        title = s["title"].lower()
        text = " ".join(block_text(b) for b in s["body"])
        low = text.lower()
        score = sum(5 * title.count(w) + low.count(w) for w in words)
        if score and all(w in title or w in low for w in words):
            i = min((low.find(w) for w in words if w in low), default=0)
            hits.append((score, "manual", s["id"], s["title"], _snip(text, i)))
    for n, (cat, q, a) in enumerate(FAQ):
        low_q, low_a = q.lower(), a.lower()
        score = sum(6 * low_q.count(w) + low_a.count(w) for w in words)
        if score and all(w in low_q or w in low_a or w in cat.lower() for w in words):
            hits.append((score + 2, "faq", n, q, _snip(a, 0)))
    hits.sort(key=lambda h: -h[0])
    return hits[:limit]


def _snip(text, i, width=150):
    start = max(0, i - 40)
    s = text[start:start + width].replace("\n", " ")
    return ("…" if start else "") + s + ("…" if start + width < len(text) else "")


def markdown():
    """The manual and FAQs as Markdown (for docs/USER_MANUAL.md)."""
    out = [f"# SpectraFind™ {APP_VERSION} user manual", "",
           "SpectraFind™ is a trademark of Ayudyog Private Limited, Kolkata, India. The same manual is built into the "
           "application (Help).", ""]
    group = None
    for s in MANUAL:
        if s["group"] != group:
            group = s["group"]
            out += [f"## {group}", ""]
        out += [f"### {s['title']}", ""]
        for kind, val in s["body"]:
            if kind == "p":
                out += [val, ""]
            elif kind == "h":
                out += [f"**{val}**", ""]
            elif kind == "steps":
                out += [f"{i}. {v}" for i, v in enumerate(val, 1)] + [""]
            elif kind == "bullets":
                out += [f"- {v}" for v in val] + [""]
            elif kind == "tip":
                out += [f"> **Tip:** {val}", ""]
            elif kind == "warn":
                out += [f"> **Important:** {val}", ""]
            elif kind == "table":
                out += ["| " + " | ".join(val[0]) + " |", "|" + "---|" * len(val[0])]
                out += ["| " + " | ".join(r) + " |" for r in val[1:]] + [""]
    out += ["## Frequently asked questions", ""]
    cat = None
    for c, q, a in FAQ:
        if c != cat:
            cat = c
            out += [f"### {c}", ""]
        out += [f"**{q}**  ", a, ""]
    return "\n".join(out)


def build_pdf(path):
    """The user manual as a branded PDF."""
    from reportlab.platypus import Spacer, PageBreak, KeepTogether
    from core import brand_pdf as B
    did = B.doc_id("MAN", APP_VERSION)
    story = B.cover("User manual", f"SpectraFind {APP_VERSION}: from spectra to a validated calibration model", did,
                    [("Version", APP_VERSION), ("Sections", str(len(MANUAL))), ("FAQs", str(len(FAQ)))],
                    eyebrow="MANUAL")
    story += [Spacer(1, 6), B.h2("Contents")]
    group = None
    for s in MANUAL:
        if s["group"] != group:
            group = s["group"]
            story.append(B.P(f"<b>{B.esc(group)}</b>", markup=True))
        story.append(B.P("    " + s["title"]))
    story.append(B.P("<b>Frequently asked questions</b>", markup=True))
    group = None
    for s in MANUAL:
        if s["group"] != group:
            group = s["group"]
            story += [PageBreak(), B.P(group.upper(), "eyebrow"), Spacer(1, 2)]
        story += [B.h2(s["title"])]
        for kind, val in s["body"]:
            if kind == "p":
                story.append(B.P(val))
            elif kind == "h":
                story.append(B.P(f"<b>{B.esc(val)}</b>", markup=True))
            elif kind in ("steps", "bullets"):
                for i, v in enumerate(val, 1):
                    story.append(B.P(f"{i}.  {v}" if kind == "steps" else f"•  {v}"))
            elif kind in ("tip", "warn"):
                story.append(B.table([["Tip" if kind == "tip" else "Important", val]], [24 * 2.835, 146 * 2.835],
                                     header=False, zebra=False))
            elif kind == "table":
                n = len(val[0])
                w = [58 * 2.835, 112 * 2.835] if n == 2 else [170 * 2.835 / n] * n
                story.append(B.table([[B.P(c) for c in r] for r in val], w))
            story.append(Spacer(1, 4))
    story += [PageBreak(), B.P("REFERENCE", "eyebrow"), B.h2("Frequently asked questions")]
    for c, q, a in FAQ:
        story.append(KeepTogether([B.P(f"<b>{B.esc(q)}</b>  <font color='#646E84'>({B.esc(c)})</font>", markup=True),
                                   B.P(a), Spacer(1, 5)]))
    return B.build(path, story, title="SpectraFind user manual", document_id=did, subject="User manual",
                   confidential="SpectraFind user manual. © Ayudyog Private Limited.")
