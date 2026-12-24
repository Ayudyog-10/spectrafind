"""Analytical procedure validation report (PDF, reportlab).

Contents: identification of software, model, protocol and data (with SHA-256 of each), the locked acceptance
criteria, the pass/fail table, details and formulas, per-spectrum results, and a signature block (handwritten
until electronic signatures arrive in compliance phase 3).

The PDF uses the standard PDF base fonts and embeds the hashes in its metadata. It is not a certified PDF/A
file; archive copies should be converted with a validated PDF/A tool if your quality system requires it.
"""


from core.protocol import CHARACTERISTIC_NAMES, QUANT_CRITERIA, QUAL_CRITERIA

_SUBS = {"≤": "<=", "≥": ">=", "–": "-", "—": "-", "→": "->", "²": "²", "σ": "s", "×": "x", "−": "-", "Σ": "sum ",
         "λ": "lambda", "χ": "chi", "α": "alpha", "·": "*", "’": "'", "“": '"', "”": '"', "…": "..."}


def _t(s):
    s = "" if s is None else str(s)
    for k, v in _SUBS.items():
        s = s.replace(k, v)
    s = s.encode("cp1252", "replace").decode("cp1252")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _v(x, d=4):
    if x is None:
        return "-"
    if isinstance(x, float):
        return f"{x:.{d}g}" if abs(x) >= 1e5 or (x != 0 and abs(x) < 1e-3) else f"{x:.{d}f}"
    return str(x)


FORMULAS = [
    "Bias = mean(pred - ref); SEP = sqrt(sum((e - bias)^2)/(n - 1)); RMSEP = sqrt(mean(e^2)); "
    "bias significant if |bias|*sqrt(n)/SEP > t(0.975, n - 1).",
    "Recovery = pred/ref*100 per measurement; mean overall and per reference level.",
    "Response: least-squares line of predicted on reference; slope with 95 % confidence interval; R^2.",
    "Repeatability: pooled RSD over cells of the same sample under the same condition, "
    "RSD_r = sqrt(sum((n_i - 1)*RSD_i^2)/sum(n_i - 1)).",
    "Intermediate precision: per sample one-way random-effects ANOVA over Day x Analyst x Instrument; "
    "s_IP^2 = MS_within + max(0, (MS_between - MS_within)/n0); RSD pooled over samples.",
    "Quantitation limit QL = 10*s_blank/S, detection limit DL = 3.3*s_blank/S (S = slope of predicted vs reference).",
    "Out-of-model check: Hotelling T^2 and Q residual against 95 % limits fitted on the calibration set.",
    "Identification (DD-SIMCA): accepted when c = N_h*h/h0 + N_v*v/v0 < chi2(1 - alpha; N_h + N_v).",
]


def build(path, *, protocol, results, model_manifest, model_path, model_sha256, data_path, data_sha256,
          rows, software, run_by):
    """rows: list of dicts with keys SampleID, Type, Reference, Predicted, Inside (per spectrum)."""
    from core import brand_pdf as B

    W = B.CONTENT_W
    lk = protocol["lock"]
    did = B.doc_id("VAL", lk["sha256"], model_sha256, data_sha256)
    quant = protocol["kind"] == "quantitative"
    facts = [("Analyte / units", f"{protocol.get('analyte') or '-'} / {protocol.get('units') or '-'}"),
             ("Reportable range", f"{_v(protocol.get('range_low'))} to {_v(protocol.get('range_high'))}" if quant
              else "Qualitative (identification)"),
             ("Model", f"{model_manifest.get('model_name')} ({model_manifest.get('task')})"),
             ("Protocol locked by", lk["prepared_by"]), ("Protocol locked", lk["locked_at"].replace("T", " ")),
             ("Run by", run_by)]
    story = B.cover(protocol["title"], protocol["purpose"], did, facts, verdict=results["overall"],
                    eyebrow="ICH Q2(R2) VALIDATION REPORT")

    # summary of characteristics
    story.append(B.h2("1  Summary of results"))
    summ = [["Characteristic", "Criteria met", "Outcome"]]
    for k, ch in results["characteristics"].items():
        met = sum(1 for c in ch["criteria"] if c["passed"])
        summ.append([CHARACTERISTIC_NAMES[k], f"{met} of {len(ch['criteria'])}", B.status_text(ch["status"])])
    story.append(B.table(summ, [W * 0.55, W * 0.2, W * 0.25]))

    # detailed results
    story.append(B.h2("2  Results against the locked acceptance criteria"))
    tbl = [["Characteristic", "Criterion", "Result", "Acceptance", "Outcome"]]
    for k, ch in results["characteristics"].items():
        for i, c in enumerate(ch["criteria"]):
            outcome = {True: "Pass", False: "FAIL", None: "Not evaluated"}[c["passed"]]
            tbl.append([CHARACTERISTIC_NAMES[k] if i == 0 else "", c["criterion"] + (f" ({c['note']})" if c["note"] else ""),
                        _v(c["value"]), c["limit"], B.status_text(outcome)])
    story.append(B.table(tbl, [W * 0.2, W * 0.36, W * 0.14, W * 0.17, W * 0.13]))

    st = results.get("sample_statistics")
    if st:
        story.append(B.h2("3  Validation sample statistics"))
        story.append(B.kv_table([
            ("Measurements / samples", f"{st['n']} / {st.get('n_samples') or '-'}"),
            ("Reference range", f"{_v(st['range_min'])} to {_v(st['range_max'])}"),
            ("R² / RMSEP / SEP / bias", f"{_v(st['r2'])} / {_v(st['rmsep'])} / {_v(st['sep'])} / {_v(st['bias'])}"),
            ("Slope (95 % CI)", f"{_v(st.get('slope'))} ({_v(st.get('slope_ci', [None])[0])} to {_v(st.get('slope_ci', [None, None])[1])})"),
            ("Intercept (95 % CI)", f"{_v(st.get('intercept'))} ({_v(st.get('intercept_ci', [None])[0])} to {_v(st.get('intercept_ci', [None, None])[1])})")]))

    story.append(B.h2(("4" if st else "3") + "  Identification of materials and records"))
    ident = [("Software", software), ("Model file", f"{model_path}\nSHA-256 {model_sha256}"),
             ("Model saved", f"{model_manifest.get('created')} by {model_manifest.get('software')}"),
             ("Protocol", f"SHA-256 {lk['sha256']}"), ("Validation data", f"{data_path}\nSHA-256 {data_sha256}"),
             ("Spectra by type", ", ".join(f"{k}: {v}" for k, v in sorted(results["counts"].items()))),
             ("Precision factors", ", ".join(results["factors"]) or "none in the data file")]
    if results.get("ignored_columns"):
        ident.append(("Columns not used", ", ".join(results["ignored_columns"])))
    story.append(B.kv_table(ident))

    story.append(B.h2("Acceptance criteria as locked"))
    names = QUANT_CRITERIA if quant else QUAL_CRITERIA
    crit = [["Characteristic", "Criteria"]]
    for k in names:
        c = protocol["criteria"].get(k, {})
        crit.append([CHARACTERISTIC_NAMES[k], "not required" if not c.get("enabled") else
                     "; ".join(f"{f} = {_v(c.get(f))}" for f in names[k] + (["bias_not_significant"] if k == "accuracy" else []))])
    story.append(B.table(crit, [W * 0.3, W * 0.7]))

    story.append(B.h2("Calculations"))
    story += [B.P("- " + f, "muted") for f in FORMULAS]
    story += [B.Spacer(1, 4), B.P("Not covered by this report: characteristics not enabled in the protocol; electronic "
                                  "signatures and audit trail (compliance phase 3). This PDF is not a certified PDF/A "
                                  "file.", "muted")]
    story += [B.Spacer(1, 10), B.signatures(("Performed by", "Reviewed by", "Approved by (QA)"))]

    from reportlab.platypus import PageBreak
    story += [PageBreak(), B.h2("Appendix A  Results per spectrum")]
    data = [["#", "Sample ID", "Type", "Reference", "Predicted", "Inside model"]]
    for i, r in enumerate(rows):
        inside = r["Inside"]
        data.append([str(i + 1), r["SampleID"], r["Type"], _v(r["Reference"]), _v(r["Predicted"]),
                     B.status_text("Pass") if inside == "yes" else B.status_text("FAIL") if inside == "NO" else inside])
    story.append(B.table(data, [W * 0.07, W * 0.25, W * 0.15, W * 0.17, W * 0.2, W * 0.16]))

    return B.build(path, story, title=f"Validation report: {protocol['title']}", document_id=did, author=run_by,
                   subject=f"protocol {lk['sha256']}; model {model_sha256}; data {data_sha256}",
                   keywords="ICH Q2(R2); SpectraFind")
