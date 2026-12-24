"""Validation protocols: acceptance criteria fixed and locked before any validation result is calculated.

A protocol is a dict. Locking records the time and who prepared it, and a SHA-256 over the canonical JSON
of everything else, so any later change to a criterion is detectable (and shows in the report). Results
can only be calculated against a locked protocol.

Criteria (all optional per characteristic, but an enabled characteristic needs all its numbers):

quantitative
  specificity   placebo_max_abs      |prediction| of every placebo/blank-matrix spectrum ≤ this (units)
                min_within_model_pct % of validation sample spectra inside the T²/Q limits ≥ this
                interferent_max_abs_bias  an interferent spectrum passes if it is flagged outside the model,
                                     or its |prediction − reference| ≤ this
  range         slope_min, slope_max predicted-vs-reference slope within these
                r2_min               R² ≥ this
                coverage_tol_pct     validation references reach both ends of the reportable range within
                                     this % of the range width
  accuracy      recovery_min/max     mean recovery (%) within these
                level_recovery_min/max  recovery at every concentration level within these
                rmsep_max            RMSEP ≤ this
                bias_not_significant bias t-test (95 %) must not be significant
  repeatability rsd_max              repeatability RSD (%) ≤ this
  intermediate_precision rsd_max     intermediate precision RSD (%) ≤ this
  limits        ql_max               quantitation limit ≤ this (needs blank measurements)
  robustness    max_abs_diff         |mean difference from the nominal condition| ≤ this for every condition
qualitative (identification)
  identification sensitivity_min_pct  % of positive samples identified as their expected class ≥ this
                 specificity_min_pct  % of negative samples rejected ≥ this
"""

import copy
import hashlib
import json
from datetime import datetime, timezone

FORMAT = "spectrafind-validation-protocol"

QUANT_CRITERIA = {
    "specificity": ["placebo_max_abs", "min_within_model_pct", "interferent_max_abs_bias"],
    "range": ["slope_min", "slope_max", "r2_min", "coverage_tol_pct"],
    "accuracy": ["recovery_min", "recovery_max", "level_recovery_min", "level_recovery_max", "rmsep_max"],
    "repeatability": ["rsd_max"],
    "intermediate_precision": ["rsd_max"],
    "limits": ["ql_max"],
    "robustness": ["max_abs_diff"],
}
QUAL_CRITERIA = {"identification": ["sensitivity_min_pct", "specificity_min_pct"]}

CHARACTERISTIC_NAMES = {
    "specificity": "Specificity / selectivity",
    "range": "Working range and response",
    "accuracy": "Accuracy",
    "repeatability": "Precision: repeatability",
    "intermediate_precision": "Precision: intermediate precision",
    "limits": "Quantitation limit",
    "robustness": "Robustness",
    "identification": "Identification (specificity of a qualitative method)",
}


class ProtocolError(Exception):
    pass


def default_protocol(kind="quantitative"):
    if kind == "qualitative":
        crit = {"identification": {"enabled": True, "sensitivity_min_pct": 95.0, "specificity_min_pct": 95.0}}
    else:
        crit = {
            "specificity": {"enabled": True, "placebo_max_abs": None, "min_within_model_pct": 95.0,
                            "interferent_max_abs_bias": None},
            "range": {"enabled": True, "slope_min": 0.95, "slope_max": 1.05, "r2_min": 0.95, "coverage_tol_pct": 5.0},
            "accuracy": {"enabled": True, "recovery_min": 98.0, "recovery_max": 102.0, "level_recovery_min": 95.0,
                         "level_recovery_max": 105.0, "rmsep_max": None, "bias_not_significant": True},
            "repeatability": {"enabled": True, "rsd_max": 2.0},
            "intermediate_precision": {"enabled": True, "rsd_max": 3.0},
            "limits": {"enabled": False, "ql_max": None},
            "robustness": {"enabled": False, "max_abs_diff": None},
        }
    return {"format": FORMAT, "version": 1, "kind": kind, "title": "", "purpose": "", "analyte": "", "units": "",
            "target_index": 0, "range_low": None, "range_high": None, "model_file": "", "model_sha256": "",
            "criteria": crit, "lock": None}


def problems(p):
    """List of reasons the protocol cannot be locked yet."""
    out = []
    if not p.get("title"):
        out.append("Give the protocol a title.")
    if not p.get("purpose"):
        out.append("State the intended purpose of the procedure.")
    if not p.get("model_sha256"):
        out.append("Select the model being validated.")
    names = QUANT_CRITERIA if p["kind"] == "quantitative" else QUAL_CRITERIA
    if p["kind"] == "quantitative":
        lo, hi = p.get("range_low"), p.get("range_high")
        if lo is None or hi is None or not float(hi) > float(lo):
            out.append("Enter the reportable range (low < high).")
    enabled = [k for k in names if p["criteria"].get(k, {}).get("enabled")]
    if not enabled:
        out.append("Enable at least one characteristic.")
    for k in enabled:
        c = p["criteria"][k]
        if k == "specificity":   # at least one specificity criterion; unused ones may stay empty
            if all(c.get(f) is None for f in names[k]):
                out.append(f"{CHARACTERISTIC_NAMES[k]}: set at least one criterion.")
            continue
        for f in names[k]:
            if c.get(f) is None:
                out.append(f"{CHARACTERISTIC_NAMES[k]}: set '{f}'.")
        for lo_f, hi_f in (("slope_min", "slope_max"), ("recovery_min", "recovery_max"),
                           ("level_recovery_min", "level_recovery_max")):
            if c.get(lo_f) is not None and c.get(hi_f) is not None and c[lo_f] > c[hi_f]:
                out.append(f"{CHARACTERISTIC_NAMES[k]}: {lo_f} is greater than {hi_f}.")
    return out


def _digest(p):
    body = {k: v for k, v in p.items() if k != "lock"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def lock(p, prepared_by):
    """Return a locked copy. Raises ProtocolError listing what is missing."""
    issues = problems(p)
    if not prepared_by.strip():
        issues.append("Enter the name of the person preparing the protocol.")
    if issues:
        raise ProtocolError("\n".join(issues))
    q = copy.deepcopy(p)
    q["lock"] = {"prepared_by": prepared_by.strip(),
                 "locked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "sha256": _digest(q)}
    return q


def verify(p):
    """True if the protocol is locked and unchanged since locking."""
    return bool(p.get("lock")) and p["lock"].get("sha256") == _digest(p)


def save(path, p):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(p, f, indent=1)


def load(path):
    with open(path, encoding="utf-8") as f:
        p = json.load(f)
    if p.get("format") != FORMAT:
        raise ProtocolError("Not a SpectraFind validation protocol.")
    if p.get("lock") and not verify(p):
        raise ProtocolError("This protocol was changed after it was locked. It cannot be used.")
    return p
