"""Spectral file readers: one entry point, read(), for the formats NIR instruments and their software export.

  Tables      .csv .tsv .txt .dat .prn .xlsx .xls .xlsm .ods   (spectra in rows or in columns, metadata detected)
  JCAMP-DX    .jdx .dx .jcm                                    (AFFN and compressed ASDF, multi-block files)
  Galactic    .spc                                             (Thermo / GRAMS "new" format, single and multi-file)
  Bruker      OPUS files (.0 .1 .2 ...)                        (AB, or sample single channel when AB is absent)
  Thermo      .spa                                             (OMNIC single spectrum)
  ASD         .asd                                             (FieldSpec / LabSpec)
  Ocean       .procspec                                        (OceanView processed spectrum)
  MATLAB      .mat                                             (largest numeric matrix, axis vector if present)
  Bundles     folders and .zip archives of any of the above

Closed formats without a published specification (for example FOSS WinISI .nir/.cal, Unscrambler .unsb) are
refused with a message naming the export to use instead (CSV or JCAMP-DX).

The binary readers follow the published format descriptions and are tested on files written to those
descriptions; confirm each with real files from your instruments before relying on it in a validated method.
"""

import io
import os
import re
import struct
import zipfile
from dataclasses import dataclass, field

import numpy as np
import pandas as pd


class ReadError(ValueError):
    pass


@dataclass
class SpectralSet:
    X: np.ndarray                       # spectra, one row each
    axis: np.ndarray | None             # x values (wavelength / wavenumber), None when the file has none
    unit: str | None = None             # "nm", "cm-1", "um" or None
    names: list = field(default_factory=list)          # sample name per row
    meta: pd.DataFrame | None = None    # other columns per row (references, IDs, conditions)
    sources: list = field(default_factory=list)        # file per row
    formats: set = field(default_factory=set)
    notes: list = field(default_factory=list)

    @property
    def n(self):
        return self.X.shape[0]

    def to_frame(self, id_col="SampleID"):
        """Table: SampleID, metadata, then one column per x value (headers are the x values)."""
        heads = [_fmt_axis(v) for v in self.axis] if self.axis is not None else [f"Spectrum {i + 1}" for i in range(self.X.shape[1])]
        spec = pd.DataFrame(self.X, columns=heads)
        meta = self.meta.reset_index(drop=True) if self.meta is not None else pd.DataFrame(index=range(self.n))
        if id_col not in meta.columns:
            meta.insert(0, id_col, self.names or [f"S{i + 1}" for i in range(self.n)])
        return pd.concat([meta, spec], axis=1)


SUPPORTED = (".csv", ".tsv", ".txt", ".dat", ".prn", ".xlsx", ".xls", ".xlsm", ".ods", ".jdx", ".dx", ".jcm",
             ".spc", ".spa", ".asd", ".procspec", ".mat", ".zip")
CLOSED = {".nir": "FOSS/WinISI", ".cal": "FOSS/WinISI", ".unsb": "Unscrambler", ".uns": "Unscrambler",
          ".vsn": "Metrohm Vision", ".sp": "PerkinElmer", ".spe": "Princeton/WinSpec"}
MAX_ZIP_BYTES = 2 * 1024 ** 3
MAX_ZIP_FILES = 20000


def _fmt_axis(v):
    return f"{v:.4f}".rstrip("0").rstrip(".")


def _is_opus(path, head):
    return re.search(r"\.\d+$", path) is not None and head[:4] == b"\x0a\x0a\xfe\xfe"


# ═══════════════════════════════ entry point ═══════════════════════════════
def read(paths, references=None, id_column=None):
    """Read one file, several files, a folder or a ZIP into one SpectralSet.

    references: optional table (DataFrame or file path) of reference values with an ID column matching the
    sample names (file names for one-spectrum files); merged into meta.
    """
    if isinstance(paths, (str, os.PathLike)):
        paths = [paths]
    sets = []
    for p in paths:
        p = str(p)
        if os.path.isdir(p):
            files = sorted(os.path.join(r, f) for r, _, fs in os.walk(p) for f in fs if not f.startswith("."))
            sets += [s for f in files if (s := _read_file_quiet(f)) is not None]
        else:
            sets += _read_path(p)
    if not sets:
        raise ReadError("No spectra found in the selected files.")
    out = combine(sets)
    if references is not None:
        merge_references(out, references, id_column)
    return out


def _read_file_quiet(path):
    ext = os.path.splitext(path)[1].lower()
    with open(path, "rb") as f:
        head = f.read(8)
    if ext in SUPPORTED or _is_opus(path, head):
        try:
            sets = _read_path(path)
            return combine(sets) if len(sets) > 1 else sets[0]
        except ReadError:
            return None
    return None


def _read_path(path):
    ext = os.path.splitext(path)[1].lower()
    with open(path, "rb") as f:
        data = f.read()
    return _read_bytes(path, ext, data)


def _read_bytes(name, ext, data):
    base = os.path.basename(name)
    if ext == ".zip":
        return _read_zip(name, data)
    if ext in CLOSED:
        raise ReadError(f"{base}: {CLOSED[ext]} {ext} files use a closed format. Export the spectra from the "
                        f"instrument software as CSV or JCAMP-DX and load that file.")
    if ext in (".xlsx", ".xls", ".xlsm", ".ods"):
        df = pd.read_excel(io.BytesIO(data), header=None)
        s = from_table(df, base)
        s.formats.add("table")
        return [s]
    if ext in (".jdx", ".dx", ".jcm"):
        return [read_jcamp(data.decode("latin-1"), base)]
    if ext == ".spc":
        return [read_spc(data, base)]
    if ext == ".spa":
        return [read_spa(data, base)]
    if ext == ".asd":
        return [read_asd(data, base)]
    if ext == ".procspec":
        return [read_procspec(data, base)]
    if ext == ".mat":
        return [read_mat(data, base)]
    if data[:4] == b"\x0a\x0a\xfe\xfe":
        return [read_opus(data, base)]
    if ext in (".csv", ".tsv", ".txt", ".dat", ".prn", ""):
        txt = data.decode("utf-8-sig", errors="replace")
        if txt.lstrip().startswith("##"):
            return [read_jcamp(txt, base)]
        s = from_table(_read_text_table(txt), base)
        s.formats.add("table")
        return [s]
    raise ReadError(f"{base}: file type {ext or '(none)'} is not supported. Supported: {', '.join(SUPPORTED)} "
                    "and Bruker OPUS.")


def _read_zip(name, data):
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise ReadError(f"{os.path.basename(name)} is not a valid ZIP file.") from e
    infos = [i for i in z.infolist() if not i.is_dir()]
    if len(infos) > MAX_ZIP_FILES or sum(i.file_size for i in infos) > MAX_ZIP_BYTES:
        raise ReadError("The ZIP archive is too large to unpack (limit 20 000 files / 2 GB).")
    if os.path.splitext(name)[1].lower() == ".procspec":
        return [read_procspec(data, os.path.basename(name))]
    out = []
    for i in sorted(infos, key=lambda i: i.filename):
        member = i.filename.replace("\\", "/")
        if member.startswith("/") or ".." in member.split("/") or "__MACOSX" in member or os.path.basename(member).startswith("."):
            continue                                    # unsafe or hidden paths are skipped, never extracted
        raw = z.read(i)
        ext = os.path.splitext(member)[1].lower()
        if ext in SUPPORTED or raw[:4] == b"\x0a\x0a\xfe\xfe":
            try:
                out += _read_bytes(member, ext, raw)
            except ReadError:
                continue
    if not out:
        raise ReadError(f"{os.path.basename(name)}: no readable spectra inside the archive.")
    return out


# ═══════════════════════════════ tables ═══════════════════════════════
def _read_text_table(txt):
    lines = [ln for ln in txt.splitlines() if ln.strip()]
    sample = "\n".join(lines[:50])
    if "\t" in sample:
        sep = "\t"
    elif sample.count(";") > sample.count(","):
        sep = ";"
    elif "," in sample:
        sep = ","
    else:
        sep = r"\s+"
    decimal = "," if sep in (";", "\t", r"\s+") and re.search(r"\d,\d", sample) and not re.search(r"\d\.\d", sample) else "."
    try:
        return pd.read_csv(io.StringIO("\n".join(lines)), sep=sep, header=None, decimal=decimal, engine="python",
                           skipinitialspace=True)
    except Exception as e:                              # noqa: BLE001
        raise ReadError(f"Could not read the text table: {e}") from e


_NUM = re.compile(r"[-+]?\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?")


def _axis_value(h):
    """Number in a column header such as 1100, '1100.5', '1100 nm', 'X1100', 'Abs_1100', '4000 cm-1'."""
    if isinstance(h, (int, float, np.integer, np.floating)) and not pd.isna(h):
        return float(h)
    if not isinstance(h, str):
        return None
    m = _NUM.findall(h)
    if len(m) != 1:
        return None
    rest = re.sub(r"[\s_()\[\]]", "", _NUM.sub("", h).lower())
    if rest not in ("", "nm", "cm-1", "cm^-1", "1/cm", "um", "µm", "x", "w", "wl", "wn", "abs", "absnm", "nmabs"):
        return None
    return float(m[0].replace(",", "."))


def _plausible_axis(vals):
    v = np.asarray(vals, float)
    if len(v) < 10 or np.isnan(v).any():
        return False
    d = np.diff(v)
    return (np.all(d > 0) or np.all(d < 0)) and 100 <= min(v[0], v[-1]) and max(v[0], v[-1]) <= 50000


def _unit_for(axis):
    lo, hi = float(np.min(axis)), float(np.max(axis))
    if hi <= 3000 and lo >= 150:
        return "nm"
    if lo >= 2000 and hi <= 50000:
        return "cm-1"
    return None


def _numeric_block(df):
    """Longest run of columns that are (almost) all numeric."""
    numeric = [pd.to_numeric(df[c], errors="coerce").notna().mean() > 0.9 for c in df.columns]
    best, cur, start = (0, 0), 0, 0
    for i, ok in enumerate(numeric + [False]):
        if ok:
            if cur == 0:
                start = i
            cur += 1
        else:
            if cur > best[1] - best[0]:
                best = (start, start + cur)
            cur = 0
    return best


def from_table(raw, name="table"):
    """Spectra from a table read without headers. Detects spectra in rows (x values in the header row) or in
    columns (x values in the first column), a single two-column spectrum, and metadata columns."""
    raw = raw.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
    raw.columns = range(raw.shape[1])
    if raw.shape[0] < 1 or raw.shape[1] < 2:
        raise ReadError(f"{name}: the table has too few rows or columns.")

    # A) header row holds the x values, spectra in rows
    header = raw.iloc[0].tolist()
    ax = [_axis_value(h) for h in header]
    idx = [i for i, v in enumerate(ax) if v is not None]
    runs = _runs(idx)
    if runs:
        lo, hi = max(runs, key=lambda r: r[1] - r[0])
        axis = np.array([ax[i] for i in range(lo, hi)], float)
        if _plausible_axis(axis) and raw.shape[0] > 1:
            body = raw.iloc[1:].reset_index(drop=True)
            X = body.iloc[:, lo:hi].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            meta = body.drop(columns=list(range(lo, hi)))
            meta.columns = [str(h) if not pd.isna(h) else f"Column {i + 1}" for i, h in zip(meta.columns, [header[c] for c in meta.columns])]
            return _finish(X, axis, meta, name, "spectra in rows")

    # B) first column holds the x values, spectra in columns (optionally a header row of sample names)
    first_is_text = pd.isna(pd.to_numeric(pd.Series([raw.iloc[0, 0]]), errors="coerce")[0])
    for skip in ((1, 0) if first_is_text else (0, 1)):
        col0 = pd.to_numeric(raw.iloc[skip:, 0], errors="coerce").to_numpy(float)
        if _plausible_axis(col0[~np.isnan(col0)]) and np.isnan(col0).mean() < 0.05:
            body = raw.iloc[skip:, 1:].apply(pd.to_numeric, errors="coerce")
            keep = ~np.isnan(col0)
            X = body.to_numpy(float)[keep].T
            names = [str(raw.iloc[0, j]).strip() for j in range(1, raw.shape[1])] if skip else []
            generic = re.compile(r"^(abs|absorbance|reflectance|transmittance|intensity|counts|y|value|log\(1/r\)|r|t|a|%?r|%?t|nan)$", re.I)
            if not names or (X.shape[0] == 1 and generic.match(names[0])):
                names = [name] if X.shape[0] == 1 else [f"{name}:{j}" for j in range(1, X.shape[0] + 1)]
            return _finish(X, col0[keep], None, name, "spectra in columns", names)

    # C) no x values: the longest numeric block (with a header row of names or not)
    has_header = pd.to_numeric(raw.iloc[0], errors="coerce").isna().mean() > 0.5
    body = raw.iloc[1:] if has_header else raw
    lo, hi = _numeric_block(body.reset_index(drop=True))
    if hi - lo < 10:
        raise ReadError(f"{name}: no block of at least 10 numeric spectral columns was found.")
    X = body.iloc[:, lo:hi].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    meta = body.drop(columns=list(range(lo, hi))).reset_index(drop=True)
    meta.columns = [str(raw.iloc[0, c]) if has_header else f"Column {c + 1}" for c in meta.columns]
    s = _finish(X, None, meta, name, "spectra in rows, no x values")
    s.notes.append(f"{name}: no wavelength/wavenumber values found; columns are matched by position.")
    return s


def _runs(idx):
    out, start = [], None
    for k, i in enumerate(idx):
        if start is None:
            start = i
        if k == len(idx) - 1 or idx[k + 1] != i + 1:
            out.append((start, i + 1))
            start = None
    return out


def _finish(X, axis, meta, name, layout, names=None):
    if meta is not None and len(meta.columns):
        meta = meta.reset_index(drop=True)
        for c in meta.columns:
            conv = pd.to_numeric(meta[c], errors="coerce")
            if conv.notna().mean() > 0.9:
                meta[c] = conv
        idc = next((c for c in meta.columns if re.search(r"sample|^id$|name|lot|batch", str(c), re.I)
                    and not pd.api.types.is_float_dtype(meta[c])), None)
        if names is None and idc is not None:
            names = meta[idc].astype(str).str.strip().tolist()
    else:
        meta = None
    if names is None:
        names = [name] if X.shape[0] == 1 else [f"{name}:{i + 1}" for i in range(X.shape[0])]
    bad = np.isnan(X).all(axis=1)
    if bad.any():
        X, names = X[~bad], [n for n, b in zip(names, bad) if not b]
        meta = meta[~bad].reset_index(drop=True) if meta is not None else None
    s = SpectralSet(X=X, axis=None if axis is None else np.asarray(axis, float),
                    unit=None if axis is None else _unit_for(axis), names=list(names), meta=meta,
                    sources=[name] * X.shape[0])
    s.notes.append(f"{name}: {X.shape[0]} spectra x {X.shape[1]} points ({layout}).")
    return s


# ═══════════════════════════════ JCAMP-DX ═══════════════════════════════
_SQZ = {"@": 0, **{c: i + 1 for i, c in enumerate("ABCDEFGHI")}, **{c: -(i + 1) for i, c in enumerate("abcdefghi")}}
_DIF = {"%": 0, **{c: i + 1 for i, c in enumerate("JKLMNOPQR")}, **{c: -(i + 1) for i, c in enumerate("jklmnopqr")}}
_DUP = {**{c: i + 1 for i, c in enumerate("STUVWXYZ")}, "s": 9}


def _asdf_line(line):
    """Values of one compressed (or plain) XYDATA line: [x, y1, y2, ...]; DIF lines give y check values."""
    tokens = []              # (kind, text): kind in AFFN, SQZ, DIF, DUP
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if c in " \t,;":
            i += 1
            continue
        if c in _SQZ or c in _DIF or c in _DUP:
            kind = "SQZ" if c in _SQZ else "DIF" if c in _DIF else "DUP"
            j = i + 1
            while j < n and (line[j].isdigit() or (line[j] == "." and kind != "DUP")):
                j += 1
            tokens.append((kind, line[i:j]))
            i = j
            continue
        if c in "+-" or c.isdigit() or c == ".":
            j = i + 1
            while j < n and (line[j].isdigit() or line[j] in ".eE" or (line[j] in "+-" and line[j - 1] in "eE")):
                j += 1
            tokens.append(("AFFN", line[i:j]))
            i = j
            continue
        i += 1
    vals, last_kind = [], None
    for kind, text in tokens:
        if kind == "AFFN":
            vals.append(float(text))
        elif kind == "SQZ":
            sign = -1 if _SQZ[text[0]] < 0 else 1
            vals.append(sign * float(str(abs(_SQZ[text[0]])) + text[1:]))
        elif kind == "DIF":
            d = float(str(abs(_DIF[text[0]])) + text[1:]) * (-1 if _DIF[text[0]] < 0 else 1)
            vals.append(vals[-1] + d)
        elif kind == "DUP":
            count = int(str(_DUP[text[0]]) + text[1:])
            prev = vals[-1]
            step = (vals[-1] - vals[-2]) if last_kind == "DIF" and len(vals) > 1 else 0.0
            for _ in range(count - 1):
                prev = prev + step
                vals.append(prev)
            continue
        last_kind = kind
    return vals, any(k == "DIF" for k, _ in tokens)


def read_jcamp(text, name="jcamp"):
    blocks, cur, data_lines, in_data = [], {}, [], None
    for raw in text.splitlines():
        line = raw.split("$$", 1)[0].rstrip()
        if line.startswith("##"):
            key, _, val = line[2:].partition("=")
            key = re.sub(r"[\s\-/_]", "", key).upper()
            val = val.strip()
            if in_data:
                cur["_data"], cur["_kind"] = data_lines, in_data
                data_lines, in_data = [], None
            if key == "TITLE" and cur and "_data" in cur:
                blocks.append(cur)
                cur = {}
            if key in ("XYDATA", "XYPOINTS", "DATATABLE"):
                in_data = "XYDATA" if "X++" in val.replace(" ", "") else "XYPOINTS"
                continue
            if key == "END":
                if cur and "_data" in cur:
                    blocks.append(cur)
                cur = {} if "_data" in cur else cur
                continue
            cur[key] = val
        elif in_data and line.strip():
            data_lines.append(line)
    if in_data:
        cur["_data"], cur["_kind"] = data_lines, in_data
    if cur and "_data" in cur:
        blocks.append(cur)
    if not blocks:
        raise ReadError(f"{name}: no XYDATA or XYPOINTS block found in the JCAMP-DX file.")

    spectra, axes, names = [], [], []
    for b in blocks:
        xf, yf = float(b.get("XFACTOR", 1) or 1), float(b.get("YFACTOR", 1) or 1)
        if b["_kind"] == "XYDATA":
            ys, prev_last = [], None
            for ln in b["_data"]:
                vals, dif = _asdf_line(ln)
                if len(vals) < 2:
                    continue
                y = vals[1:]
                if dif and prev_last is not None and ys and abs(y[0] - prev_last) < 1e-9 * max(1, abs(prev_last)):
                    y = y[1:]                    # DIF Y-check value repeats the last ordinate of the previous line
                ys += y
                prev_last = vals[-1]
            y = np.array(ys, float) * yf
            npts = int(float(b.get("NPOINTS", len(y))))
            y = y[:npts]
            if "FIRSTX" in b and "LASTX" in b:
                x = np.linspace(float(b["FIRSTX"]), float(b["LASTX"]), len(y))
            else:
                x = np.arange(len(y), dtype=float) * xf
        else:
            nums = [float(v) for ln in b["_data"] for v in re.split(r"[\s,;]+", ln.strip()) if v]
            arr = np.array(nums, float).reshape(-1, 2)
            x, y = arr[:, 0] * xf, arr[:, 1] * yf
        spectra.append(y)
        axes.append(x)
        names.append(b.get("TITLE") or name)
    unit = None
    xunits = (blocks[0].get("XUNITS") or "").upper()
    if "NANO" in xunits or xunits == "NM":
        unit = "nm"
    elif "CM" in xunits:
        unit = "cm-1"
    elif "MICRO" in xunits:
        unit = "um"
    sets = [SpectralSet(X=s[None, :], axis=a, unit=unit or _unit_for(a), names=[n if len(spectra) > 1 else name],
                        sources=[name], formats={"JCAMP-DX"}) for s, a, n in zip(spectra, axes, names)]
    out = combine(sets) if len(sets) > 1 else sets[0]
    out.notes.append(f"{name}: JCAMP-DX, {len(spectra)} spectrum/spectra, y units {blocks[0].get('YUNITS', '?')}.")
    return out


# ═══════════════════════════════ Galactic SPC ═══════════════════════════════
_SPC_X = {1: "cm-1", 2: "um", 3: "nm"}


def read_spc(data, name="spc"):
    if len(data) < 512:
        raise ReadError(f"{name}: too short for an SPC file.")
    flags, version = data[0], data[1]
    if version != 0x4B:
        raise ReadError(f"{name}: SPC version 0x{version:02X} is not supported (only the common 'new' LSB format, "
                        "0x4B). Re-save the file from GRAMS or export JCAMP-DX.")
    fexp = struct.unpack_from("<b", data, 3)[0]
    npts = struct.unpack_from("<i", data, 4)[0]
    first, last = struct.unpack_from("<dd", data, 8)
    nsub = struct.unpack_from("<i", data, 24)[0]
    xtype = data[28]
    tsprec, tmulti, txyxys, txvals = flags & 0x01, flags & 0x04, flags & 0x40, flags & 0x80
    pos = 512
    xcommon = None
    if txvals and not txyxys:
        xcommon = np.frombuffer(data, "<f4", npts, pos).astype(float)
        pos += 4 * npts
    elif not txvals:
        xcommon = np.linspace(first, last, npts)
    spectra, axes = [], []
    for k in range(max(1, nsub if tmulti else 1)):
        subexp = struct.unpack_from("<b", data, pos + 1)[0]
        subnpts = struct.unpack_from("<i", data, pos + 16)[0]
        pos += 32
        n = subnpts if txyxys and subnpts > 0 else npts
        if txyxys:
            x = np.frombuffer(data, "<f4", n, pos).astype(float)
            pos += 4 * n
        else:
            x = xcommon
        e = subexp if tmulti else fexp
        if e == -128:
            y = np.frombuffer(data, "<f4", n, pos).astype(float)
            pos += 4 * n
        elif tsprec:
            y = np.frombuffer(data, "<i2", n, pos).astype(float) * 2.0 ** (e - 16)
            pos += 2 * n
        else:
            y = np.frombuffer(data, "<i4", n, pos).astype(float) * 2.0 ** (e - 32)
            pos += 4 * n
        spectra.append(y)
        axes.append(x)
    sets = [SpectralSet(X=y[None, :], axis=x, unit=_SPC_X.get(xtype) or _unit_for(x),
                        names=[name if len(spectra) == 1 else f"{name}:{i + 1}"], sources=[name], formats={"SPC"})
            for i, (y, x) in enumerate(zip(spectra, axes))]
    out = combine(sets) if len(sets) > 1 else sets[0]
    out.notes.append(f"{name}: Galactic SPC, {len(spectra)} spectrum/spectra.")
    return out


# ═══════════════════════════════ Bruker OPUS ═══════════════════════════════
def _opus_params(data, offset, size):
    out, cur, end = {}, offset, offset + size
    while cur + 8 <= end:
        key = data[cur:cur + 3].decode("latin-1", "replace")
        if key.startswith("END"):
            break
        typ, psize = struct.unpack_from("<hh", data, cur + 4)
        raw = data[cur + 8:cur + 8 + 2 * psize]
        if typ == 0:
            val = struct.unpack_from("<i", raw)[0] if len(raw) >= 4 else None
        elif typ == 1:
            val = struct.unpack_from("<d", raw)[0] if len(raw) >= 8 else None
        else:
            val = raw.split(b"\x00", 1)[0].decode("latin-1", "replace")
        out[key] = val
        cur += 8 + 2 * psize
    return out


def read_opus(data, name="opus"):
    if data[:4] != b"\x0a\x0a\xfe\xfe":
        raise ReadError(f"{name}: not a Bruker OPUS file.")
    blocks, cur = [], 24
    while cur + 12 <= min(504, len(data)):
        dtype, ctype, ttype = data[cur], data[cur + 1], data[cur + 2]
        length, offset = struct.unpack_from("<ii", data, cur + 4)
        if offset <= 0:
            break
        blocks.append((dtype, ctype, ttype, 4 * length, offset))
        cur += 12
    # data series and their parameter blocks: AB (15 / 31); sample single channel (7 / 23, channel 4)
    choice = None
    for data_type, param_type, label in ((15, 31, "absorbance (AB)"), (7, 23, "sample single channel (ScSm)")):
        d = [b for b in blocks if b[0] == data_type and (data_type == 15 or b[1] == 4)]
        p = [b for b in blocks if b[0] == param_type and (param_type == 31 or b[1] == 4)]
        if d and p:
            choice = (d[0], p[0], label)
            break
    if choice is None:
        raise ReadError(f"{name}: no absorbance or single-channel data block found in the OPUS file.")
    (_, _, _, dlen, doff), (_, _, _, plen, poff), label = choice
    prm = _opus_params(data, poff, plen)
    try:
        npt, fxv, lxv = int(prm["NPT"]), float(prm["FXV"]), float(prm["LXV"])
    except (KeyError, TypeError) as e:
        raise ReadError(f"{name}: the OPUS data parameters (NPT, FXV, LXV) are missing.") from e
    y = np.frombuffer(data, "<f4", npt, doff).astype(float) * float(prm.get("CSF") or 1.0)
    x = np.linspace(fxv, lxv, npt)
    unit = {"WN": "cm-1", "MI": "um", "NM": "nm"}.get(str(prm.get("DXU", "WN")).strip(), _unit_for(x))
    s = SpectralSet(X=y[None, :], axis=x, unit=unit, names=[name], sources=[name], formats={"OPUS"})
    s.notes.append(f"{name}: Bruker OPUS, {label}, {npt} points.")
    return s


# ═══════════════════════════════ Thermo OMNIC SPA ═══════════════════════════════
def read_spa(data, name="spa"):
    if len(data) < 600:
        raise ReadError(f"{name}: too short for an OMNIC SPA file.")
    npts = struct.unpack_from("<i", data, 564)[0]
    xmax, xmin = struct.unpack_from("<ff", data, 576)
    pos, offset = 304, None
    while pos + 10 <= min(len(data), 304 + 16 * 64):
        key = struct.unpack_from("<H", data, pos)[0]
        if key == 3:
            offset = struct.unpack_from("<I", data, pos + 2)[0]
            break
        pos += 16
    if offset is None or npts <= 0 or offset + 4 * npts > len(data):
        raise ReadError(f"{name}: the spectrum data could not be located in the SPA file.")
    y = np.frombuffer(data, "<f4", npts, offset).astype(float)
    x = np.linspace(xmax, xmin, npts)
    title = data[30:286].split(b"\x00", 1)[0].decode("latin-1", "replace").strip() or name
    s = SpectralSet(X=y[None, :], axis=x, unit="cm-1" if xmin > 1000 else _unit_for(x), names=[title],
                    sources=[name], formats={"SPA"})
    s.notes.append(f"{name}: Thermo OMNIC SPA, {npts} points.")
    return s


# ═══════════════════════════════ ASD ═══════════════════════════════
def read_asd(data, name="asd"):
    if len(data) < 484 or data[:3].lower() not in (b"asd", b"as6", b"as7", b"as8"):
        raise ReadError(f"{name}: not an ASD spectrum file.")
    data_type = data[186]
    start, step = struct.unpack_from("<ff", data, 191)
    fmt = data[199]
    channels = struct.unpack_from("<H", data, 204)[0]
    dt = {0: "<f4", 1: "<i4", 2: "<f8"}.get(fmt)
    if dt is None:
        raise ReadError(f"{name}: unknown ASD data format {fmt}.")
    y = np.frombuffer(data, dt, channels, 484).astype(float)
    x = start + step * np.arange(channels)
    kind = {0: "raw", 1: "reflectance", 2: "radiance", 4: "irradiance"}.get(data_type, f"type {data_type}")
    s = SpectralSet(X=y[None, :], axis=x, unit="nm", names=[name], sources=[name], formats={"ASD"})
    s.notes.append(f"{name}: ASD, {kind}, {channels} channels.")
    return s


# ═══════════════════════════════ Ocean ProcSpec ═══════════════════════════════
def read_procspec(data, name="procspec"):
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise ReadError(f"{name}: not a valid ProcSpec (ZIP) file.") from e
    xml = next((z.read(i).decode("utf-8", "replace") for i in z.infolist() if i.filename.lower().endswith(".xml")
                and "ps_" in i.filename.lower()), None)
    if xml is None:
        raise ReadError(f"{name}: no spectrum XML inside the ProcSpec file.")

    def arr(tag):
        m = re.search(rf"<{tag}>(.*?)</{tag}>", xml, re.S)
        return None if m is None else np.array([float(v) for v in re.findall(r"<double>([^<]+)</double>", m.group(1))])
    x, y = arr("channelWavelengths"), arr("processedPixels")
    if x is None or y is None or len(x) != len(y):
        raise ReadError(f"{name}: wavelengths or processed values missing in the ProcSpec file.")
    s = SpectralSet(X=y[None, :], axis=x, unit="nm", names=[name], sources=[name], formats={"ProcSpec"})
    s.notes.append(f"{name}: Ocean ProcSpec, {len(y)} points.")
    return s


# ═══════════════════════════════ MATLAB ═══════════════════════════════
def read_mat(data, name="mat"):
    from scipy.io import loadmat
    try:
        m = loadmat(io.BytesIO(data))
    except Exception as e:                              # noqa: BLE001 (v7.3 files are HDF5)
        raise ReadError(f"{name}: could not read the MATLAB file ({e}). Save it with -v7 or export CSV.") from e
    arrays = {k: np.asarray(v) for k, v in m.items() if not k.startswith("__") and isinstance(v, np.ndarray)
              and v.dtype.kind in "fiu"}
    mats = {k: v for k, v in arrays.items() if v.ndim == 2 and min(v.shape) >= 1 and max(v.shape) >= 10}
    if not mats:
        raise ReadError(f"{name}: no numeric matrix found in the MATLAB file.")
    key, X = max(mats.items(), key=lambda kv: kv[1].size)
    X = X.astype(float)
    axis = None
    for k, v in arrays.items():
        if k == key:
            continue
        v = v.ravel().astype(float)
        if len(v) in X.shape and _plausible_axis(v):
            if len(v) == X.shape[0] and len(v) != X.shape[1]:
                X = X.T
            axis = v
            break
    s = SpectralSet(X=X, axis=axis, unit=None if axis is None else _unit_for(axis),
                    names=[f"{name}:{i + 1}" for i in range(X.shape[0])], sources=[name] * X.shape[0], formats={"MAT"})
    s.notes.append(f"{name}: MATLAB variable '{key}', {X.shape[0]} spectra x {X.shape[1]} points.")
    return s


# ═══════════════════════════════ combining and axes ═══════════════════════════════
def to_unit(axis, unit, target):
    """Convert x values between nm, um and cm-1."""
    if unit == target or unit is None or target is None:
        return np.asarray(axis, float)
    nm = {"nm": lambda a: a, "um": lambda a: a * 1000.0, "cm-1": lambda a: 1e7 / a}[unit](np.asarray(axis, float))
    return {"nm": nm, "um": nm / 1000.0, "cm-1": 1e7 / nm}[target]


def resample(X, axis, target, unit=None, target_unit=None, tol=None):
    """Spectra on `axis` interpolated (linear) onto `target`. Refuses to extrapolate beyond the measured range."""
    a = to_unit(axis, unit, target_unit) if unit and target_unit else np.asarray(axis, float)
    t = np.asarray(target, float)
    order = np.argsort(a)
    a, X = a[order], np.asarray(X, float)[:, order]
    step = np.median(np.abs(np.diff(a))) if len(a) > 1 else 0
    tol = step / 2 if tol is None else tol
    if t.min() < a[0] - tol or t.max() > a[-1] + tol:
        raise ReadError(f"The spectra cover {a[0]:.1f}-{a[-1]:.1f}, which does not include the required range "
                        f"{t.min():.1f}-{t.max():.1f}; SpectraFind does not extrapolate.")
    return np.vstack([np.interp(t, a, row) for row in X])


def combine(sets):
    """One SpectralSet from several. Different x axes are interpolated onto the first set's axis, limited to the
    range all files cover."""
    sets = [s for s in sets if s is not None and s.n]
    if len(sets) == 1:
        return sets[0]
    notes = [n for s in sets for n in s.notes]
    with_axis = [s for s in sets if s.axis is not None]
    if with_axis and len(with_axis) != len(sets):
        raise ReadError("Some files have wavelength values and some do not; they cannot be combined.")
    if not with_axis:
        p = {s.X.shape[1] for s in sets}
        if len(p) > 1:
            raise ReadError("The files have different numbers of points and no wavelength values to align them.")
        X, axis, unit = np.vstack([s.X for s in sets]), None, None
    else:
        ref = with_axis[0]
        unit = ref.unit
        same = all(s.axis.shape == ref.axis.shape and np.allclose(to_unit(s.axis, s.unit, unit), ref.axis) for s in sets)
        if same:
            X, axis = np.vstack([s.X for s in sets]), ref.axis
        else:
            conv = [to_unit(s.axis, s.unit, unit) for s in sets]
            lo = max(min(c[0], c[-1]) for c in conv)
            hi = min(max(c[0], c[-1]) for c in conv)
            axis = ref.axis[(ref.axis >= lo) & (ref.axis <= hi)]
            X = np.vstack([resample(s.X, c, axis) for s, c in zip(sets, conv)])
            notes.append(f"Files had different x axes; all were interpolated onto {len(axis)} points of "
                         f"{os.path.basename(ref.sources[0])} ({axis.min():.1f}-{axis.max():.1f} {unit or ''}).")
    metas = [s.meta if s.meta is not None else pd.DataFrame(index=range(s.n)) for s in sets]
    meta = pd.concat(metas, ignore_index=True)
    meta = meta if len(meta.columns) else None
    return SpectralSet(X=X, axis=axis, unit=unit, names=[n for s in sets for n in s.names], meta=meta,
                       sources=[f for s in sets for f in s.sources], formats=set().union(*[s.formats for s in sets]),
                       notes=notes)


def merge_references(s, references, id_column=None):
    """Add reference values (and other columns) from a table, matched on sample name or file name."""
    if not isinstance(references, pd.DataFrame):
        p = str(references)
        references = pd.read_csv(p) if p.lower().endswith((".csv", ".txt")) else pd.read_excel(p)
    ref = references.copy()
    idc = id_column or next((c for c in ref.columns if re.search(r"sample|^id$|name|file", str(c), re.I)), ref.columns[0])
    key = ref[idc].astype(str).str.strip()
    stem = lambda v: os.path.splitext(os.path.basename(str(v)))[0].strip().lower()
    lookup = {stem(k): i for i, k in enumerate(key)}
    rows = [lookup.get(stem(n), lookup.get(stem(src))) for n, src in zip(s.names, s.sources)]
    missing = [n for n, r in zip(s.names, rows) if r is None]
    add = pd.DataFrame([ref.drop(columns=[idc]).iloc[r].to_dict() if r is not None else {} for r in rows])
    s.meta = add if s.meta is None else pd.concat([s.meta.reset_index(drop=True), add], axis=1)
    s.notes.append(f"References matched for {len(rows) - len(missing)} of {len(rows)} spectra"
                   + (f"; not found: {', '.join(missing[:5])}{' ...' if len(missing) > 5 else ''}" if missing else "") + ".")
    return s


# ═══════════════════════════════ matching a saved model ═══════════════════════════════
FILETYPES = [("Spectral files", "*.csv *.tsv *.txt *.dat *.prn *.xlsx *.xls *.xlsm *.ods *.jdx *.dx *.jcm *.spc "
              "*.spa *.asd *.procspec *.mat *.zip *.0 *.1 *.2 *.3 *.4 *.5"), ("All files", "*.*")]


def model_axis(manifest):
    """x values of the raw spectra the model was built on, or None."""
    manifest = {**(manifest.get("extra") or {}), **manifest}
    w = manifest.get("raw_wavelengths")
    if w and all(v is not None for v in w):
        return np.asarray(w, float)
    heads = manifest.get("raw_spectral_headers")
    if heads:
        vals = [_axis_value(h) for h in heads]
        if all(v is not None for v in vals) and _plausible_axis(vals):
            return np.asarray(vals, float)
    return None


def align_to_model(s, manifest, n_columns):
    """Raw spectra in the model's column order. Interpolates onto the model's x values when the files have their own
    axis (never extrapolates); without x values the column count must match (extra leading numeric columns are
    moved to the sample information). Returns (X, note)."""
    target = model_axis(manifest)
    if target is not None and len(target) != n_columns:
        target = None
    if s.axis is not None and target is not None:
        tunit = _unit_for(target)
        conv = to_unit(s.axis, s.unit, tunit) if s.unit and tunit else s.axis
        if len(conv) == len(target) and np.allclose(conv, target, atol=1e-6 * np.abs(target).max()):
            return s.X, "Spectra are on the model's wavelength grid."
        X = resample(s.X, conv, target)
        return X, (f"Spectra interpolated from {len(conv)} points ({min(conv[0], conv[-1]):.1f}-{max(conv[0], conv[-1]):.1f}) "
                   f"onto the model's {len(target)} points ({target.min():.1f}-{target.max():.1f} {tunit or ''}).")
    if s.X.shape[1] == n_columns:
        note = "Columns matched by position (no wavelength values in the files or the model)."
        return s.X, note
    if s.X.shape[1] > n_columns and s.axis is None:
        k = s.X.shape[1] - n_columns
        extra = pd.DataFrame(s.X[:, :k], columns=[f"Column {i + 1}" for i in range(k)])
        s.meta = extra if s.meta is None else pd.concat([s.meta.reset_index(drop=True), extra], axis=1)
        return s.X[:, k:], f"The last {n_columns} numeric columns were taken as spectra; {k} column(s) before them kept as sample information."
    raise ReadError(f"The files have {s.X.shape[1]} spectral points but the model needs {n_columns}, and there are no "
                    "wavelength values to align them.")


def has_real_names(s):
    """True when sample names come from an ID column or one file per spectrum, not row numbers."""
    return not all(re.fullmatch(re.escape(src) + r":\d+", n) for n, src in zip(s.names, s.sources))
