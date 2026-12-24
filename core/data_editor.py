"""Data editor model: the loaded table as an editable spreadsheet (no Tk here).

The editor keeps every row and column that was loaded. Excluding a sample (row) or a variable (column)
only marks it: it stays in the table, shown greyed out, and can be included again. What the rest of
SpectraFind sees, `active()`, is the included rows, in the current display order, with the included
reference and spectral columns.

Rows are identified by a stable key (their position when loaded), so sorting never changes which rows
belong to a sample set. Columns are identified by their position in the loaded table; loaded columns are
never inserted or deleted, so these positions are stable too.

Computed reference columns are the one exception: they are added after the loaded columns, so the loaded
positions (and the Load data page's column numbers) stay valid. Each holds a formula over the reference,
metadata and earlier computed columns, e.g. ``[Protein] / [Dry matter] * 100``. Their cells cannot be typed
into; they are worked out again whenever a cell they depend on changes, and after undo and redo.

Every change is one undoable step. A step records the cells it changed (old and new values) and the
editor's other state (order, exclusions, sets, computed columns) before and after, so undo and redo are exact.
"""

import ast
import copy
import math
import re

import numpy as np
import pandas as pd

ROLE_ID, ROLE_REF, ROLE_SPEC, ROLE_META = "id", "reference", "spectral", "metadata"


class EditError(ValueError):
    """A change the editor refuses (the message is for the user)."""


def parse_number(value):
    """Float from a cell value; accepts a decimal comma ("1,25") and surrounding spaces. None if not a number."""
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, float, np.integer, np.floating)):
        v = float(value)
        return None if math.isnan(v) else v
    s = str(value).strip().replace("\u2212", "-")
    if not s:
        return None
    if re.fullmatch(r"[-+]?\d+,\d+(?:[eE][-+]?\d+)?", s):
        s = s.replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return None if math.isnan(v) or math.isinf(v) else v


def parse_block(text):
    """Rows of cells from clipboard text (tab-separated, as Excel copies; a single column may use newlines only)."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    return [ln.split("\t") for ln in lines]


def to_tsv(rows):
    """Tab-separated text for the clipboard (Excel pastes it as cells)."""
    return "\n".join("\t".join("" if v is None else _fmt(v) for v in r) for r in rows)


def _fmt(v):
    if isinstance(v, (float, np.floating)):
        return "" if math.isnan(v) else repr(float(v)) if abs(v) < 1e15 else f"{v:g}"
    return str(v)


# ---------------------------------------------------------------------- formulas for computed columns
def _safe_log(a):
    return np.log(np.where(a > 0, a, np.nan))


def _safe_log10(a):
    return np.log10(np.where(a > 0, a, np.nan))


def _safe_sqrt(a):
    return np.sqrt(np.where(a >= 0, a, np.nan))


FUNCTIONS = {
    "log": (_safe_log, 1), "ln": (_safe_log, 1), "log10": (_safe_log10, 1), "exp": (np.exp, 1),
    "sqrt": (_safe_sqrt, 1), "abs": (np.abs, 1), "min": (np.minimum, 2), "max": (np.maximum, 2),
    "round": (lambda a, d: np.round(a, int(np.nanmax(d)) if np.isfinite(d).any() else 0), 2),
}
_BINOPS = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.divide, ast.Pow: np.power}
FORMULA_HELP = ("Write the formula with column names in square brackets, e.g. [Protein] / [Dry matter] * 100. "
                "[#3] means column 3. Use + - * / ^ and brackets, and log (natural), log10, exp, sqrt, abs, "
                "min(a, b), max(a, b), round(a, digits).")


class Formula:
    """A parsed formula: `refs` are the column positions it reads; `evaluate(get_column)` gives the values."""

    def __init__(self, text, tree, refs):
        self.text, self._tree, self.refs = text, tree, refs

    def evaluate(self, get_column, n_rows):
        with np.errstate(all="ignore"):
            out = np.asarray(self._eval(self._tree.body, get_column), dtype=float)
        out = np.broadcast_to(out, (n_rows,)).astype(float).copy()
        out[~np.isfinite(out)] = np.nan
        return out

    def _eval(self, node, get):
        if isinstance(node, ast.Constant):
            return float(node.value)
        if isinstance(node, ast.Name):
            return get(int(node.id[3:]))                       # "__c12" -> column 12
        if isinstance(node, ast.UnaryOp):
            v = self._eval(node.operand, get)
            return -v if isinstance(node.op, ast.USub) else v
        if isinstance(node, ast.BinOp):
            return _BINOPS[type(node.op)](self._eval(node.left, get), self._eval(node.right, get))
        if isinstance(node, ast.Call):
            fn, _n = FUNCTIONS[node.func.id]
            return fn(*[np.asarray(self._eval(a, get), dtype=float) for a in node.args])
        raise EditError("This formula cannot be worked out.")         # parse_formula only lets the above through


def parse_formula(text, columns, allowed):
    """Formula from text. `columns` are the column names; `allowed` the positions a formula may read.
    Column references: [Name] (exact, else ignoring case) or [#N] (1-based column number)."""
    text = str(text or "").strip()
    if not text:
        raise EditError("Write a formula.")
    refs = []

    def column_by_name(name):
        name = name.strip()
        m = re.fullmatch(r"#\s*(\d+)", name)
        if m:
            c = int(m.group(1)) - 1
            if not 0 <= c < len(columns):
                raise EditError(f"There is no column {m.group(1)}.")
        else:
            hits = [i for i, col in enumerate(columns) if col == name] or \
                   [i for i, col in enumerate(columns) if col.strip().lower() == name.lower()]
            if not hits:
                raise EditError(f"There is no column \u201c{name}\u201d.")
            if len(hits) > 1:
                raise EditError(f"Two columns are called \u201c{name}\u201d: use its number instead, e.g. [#{hits[0] + 1}].")
            c = hits[0]
        if c not in allowed:
            raise EditError(f"A computed column can use reference, metadata and earlier computed columns, not "
                            f"\u201c{columns[c]}\u201d.")
        if c not in refs:
            refs.append(c)
        return f" __c{c} "

    src = re.sub(r"\[([^\[\]]*)\]", lambda m: column_by_name(m.group(1)), text).replace("^", "**").strip()
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError:
        raise EditError("The formula is not complete or has a typo (check the brackets and operators).") from None

    for node in ast.walk(tree):
        if isinstance(node, (ast.Expression, ast.Load, ast.operator, ast.unaryop)):
            if isinstance(node, ast.operator) and type(node) not in _BINOPS:
                raise EditError("Use only + - * / and ^ in a formula.")
            if isinstance(node, ast.unaryop) and not isinstance(node, (ast.USub, ast.UAdd)):
                raise EditError("Use only + - * / and ^ in a formula.")
            continue
        if isinstance(node, (ast.BinOp, ast.UnaryOp)):
            continue
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise EditError("Put column names in square brackets, e.g. [Protein].")
            continue
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS or node.keywords:
                raise EditError(f"Unknown function. Functions: {', '.join(sorted(FUNCTIONS))}.")
            want = FUNCTIONS[node.func.id][1]
            if len(node.args) != want:
                raise EditError(f"{node.func.id}() takes {want} value{'s' * (want != 1)}.")
            continue
        if isinstance(node, ast.Name):
            if node.id.startswith("__c") or node.id in FUNCTIONS:
                continue
            raise EditError(f"\u201c{node.id}\u201d is not a column name here: put column names in square "
                            f"brackets, e.g. [{node.id}].")
        raise EditError("Use only numbers, columns in [brackets], + - * / ^ and the listed functions.")
    for node in ast.walk(tree):                                   # a function name on its own is not a value
        if isinstance(node, ast.Name) and node.id in FUNCTIONS:
            parent_ok = any(isinstance(p, ast.Call) and p.func is node for p in ast.walk(tree))
            if not parent_ok:
                raise EditError(f"{node.id} needs brackets, e.g. {node.id}([Protein]).")
    if not refs:
        raise EditError("A computed column must use at least one column, e.g. [Protein] * 6.25.")
    return Formula(text, tree, refs)


class EditableDataset:
    """The loaded table with roles per column, exclusions, named sets, sorting, find and undo/redo."""

    def __init__(self, frame, ref_cols, spec_cols, id_col=None, wavelengths=None):
        frame = pd.DataFrame(frame).reset_index(drop=True)
        n_cols = frame.shape[1]
        ref_cols, spec_cols = [int(c) for c in ref_cols], [int(c) for c in spec_cols]
        if not ref_cols or not spec_cols:
            raise EditError("The table needs at least one reference column and one spectral column.")
        if any(c < 0 or c >= n_cols for c in ref_cols + spec_cols) or (id_col is not None and not 0 <= id_col < n_cols):
            raise EditError("A column number is outside the table.")
        self.columns = [str(c) for c in frame.columns]
        self.roles = [ROLE_META] * n_cols
        for c in spec_cols:
            self.roles[c] = ROLE_SPEC
        for c in ref_cols:
            self.roles[c] = ROLE_REF
        if id_col is not None:
            self.roles[id_col] = ROLE_ID
        self.id_col = id_col
        self.ref_cols, self.spec_cols = ref_cols, spec_cols
        # cell storage: one Python list per column (object values for text columns, floats for numeric ones)
        self._cols = []
        for c in range(n_cols):
            col = frame.iloc[:, c]
            if self.roles[c] in (ROLE_REF, ROLE_SPEC):
                self._cols.append(pd.to_numeric(col, errors="coerce").astype(float).to_numpy().copy())
            else:
                self._cols.append(np.array([None if (isinstance(v, float) and math.isnan(v)) else v
                                            for v in col.tolist()], dtype=object))
        self.n_rows = len(frame)
        if wavelengths is not None and len(wavelengths) == len(spec_cols):
            self.wavelengths = np.asarray(wavelengths, dtype=float)
        else:
            self.wavelengths = np.arange(1, len(spec_cols) + 1, dtype=float)
        self.order = list(range(self.n_rows))        # display order: row keys
        self.row_excluded = set()
        self.col_excluded = set()
        self.sample_sets = {}                         # name -> set of row keys
        self.variable_sets = {}                       # name -> set of column positions (spectral columns)
        self.variable_set_in_use = None               # a variable set the model page chose, or None = all included
        self.n_loaded = n_cols                        # computed columns come after the loaded ones
        self.computed = []                            # [{"name", "formula"}] in column order
        self._undo, self._redo = [], []
        self.revision = 0

    # ------------------------------------------------------------------ reading
    @property
    def n_cols(self):
        return len(self.columns)

    def is_numeric(self, col):
        return self.roles[col] in (ROLE_REF, ROLE_SPEC)

    def value(self, key, col):
        v = self._cols[col][key]
        if isinstance(v, (float, np.floating)) and math.isnan(v):
            return None
        return v

    def display_rows(self):
        """The table as shown: a list of rows (display order) of values, None for empty cells."""
        return [[self.value(k, c) for c in range(self.n_cols)] for k in self.order]

    def key_at(self, row_pos):
        return self.order[row_pos]

    def pos_of(self, key):
        return self.order.index(key)

    def label(self, key):
        """Name of a row for messages: its sample ID, or its number when loaded."""
        if self.id_col is not None:
            v = self.value(key, self.id_col)
            if v is not None:
                return str(v)
        return f"row {key + 1}"

    # ------------------------------------------------------------------ undo machinery
    def _meta(self):
        return dict(order=list(self.order), row_excluded=set(self.row_excluded), col_excluded=set(self.col_excluded),
                    sample_sets=copy.deepcopy(self.sample_sets), variable_sets=copy.deepcopy(self.variable_sets),
                    variable_set_in_use=self.variable_set_in_use, computed=copy.deepcopy(self.computed))

    def _restore(self, meta):
        self.order = list(meta["order"])
        self.row_excluded = set(meta["row_excluded"])
        self.col_excluded = set(meta["col_excluded"])
        self.sample_sets = copy.deepcopy(meta["sample_sets"])
        self.variable_sets = copy.deepcopy(meta["variable_sets"])
        self.variable_set_in_use = meta["variable_set_in_use"]
        self.computed = copy.deepcopy(meta["computed"])
        self._rebuild_computed()

    def _commit(self, label, cells, before):
        after = self._meta()
        if not cells and after == before:
            return False
        self._undo.append(dict(label=label, cells=cells, before=before, after=after))
        self._redo.clear()
        self.revision += 1
        return True

    def can_undo(self):
        return bool(self._undo)

    def can_redo(self):
        return bool(self._redo)

    def undo_label(self):
        return self._undo[-1]["label"] if self._undo else None

    def redo_label(self):
        return self._redo[-1]["label"] if self._redo else None

    def undo(self):
        if not self._undo:
            return None
        step = self._undo.pop()
        for key, col, old, _new in reversed(step["cells"]):
            self._cols[col][key] = old
        self._restore(step["before"])
        self._redo.append(step)
        self.revision += 1
        return step["label"]

    def redo(self):
        if not self._redo:
            return None
        step = self._redo.pop()
        for key, col, _old, new in step["cells"]:
            self._cols[col][key] = new
        self._restore(step["after"])
        self._undo.append(step)
        self.revision += 1
        return step["label"]

    # ------------------------------------------------------------------ editing cells
    def check(self, col, value):
        """(ok, stored value). Reference and spectral columns take numbers only; other columns any text;
        computed columns nothing (their formula fills them)."""
        if self.is_computed(col):
            return False, None
        if self.is_numeric(col):
            v = parse_number(value)
            return (v is not None), v
        if value is None:
            return True, None
        s = str(value)
        if col == self.id_col and not s.strip():
            return False, None
        return True, (s if s.strip() else None)

    def set_cells(self, changes, label="Edit cells"):
        """Change cells: changes = [(row_pos, col, value), ...] in display positions. Cells whose value is
        refused (text in a numeric column, an empty sample ID) are left as they were. Returns (changed, refused)
        where refused lists (row_pos, col, value)."""
        before = self._meta()
        cells, refused = [], []
        for row_pos, col, value in changes:
            if not (0 <= row_pos < self.n_rows and 0 <= col < self.n_cols):
                refused.append((row_pos, col, value))
                continue
            ok, v = self.check(col, value)
            if not ok:
                refused.append((row_pos, col, value))
                continue
            key = self.order[row_pos]
            old = self._cols[col][key]
            if _same(old, v):
                continue
            self._cols[col][key] = v
            cells.append((key, col, old, v))
        if cells and self.computed:
            self._rebuild_computed()
        self._commit(label, cells, before)
        return len(cells), refused

    def paste(self, row_pos, col, text_or_rows, label="Paste"):
        """Paste a block (clipboard text or rows of values) with its top-left cell at (row_pos, col).
        The block is clipped to the table: pasting never adds rows or columns. Returns (changed, refused, clipped)."""
        rows = parse_block(text_or_rows) if isinstance(text_or_rows, str) else text_or_rows
        changes, clipped = [], 0
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                if row_pos + i < self.n_rows and col + j < self.n_cols:
                    changes.append((row_pos + i, col + j, v))
                else:
                    clipped += 1
        changed, refused = self.set_cells(changes, label)
        return changed, refused, clipped

    def copy_text(self, row_positions, cols, header=False):
        """Tab-separated text of a block (display positions), optionally with the column names first."""
        rows = [[self.columns[c] for c in cols]] if header else []
        rows += [[self.value(self.order[r], c) for c in cols] for r in row_positions]
        return to_tsv(rows)

    # ------------------------------------------------------------------ exclusions
    def set_rows_excluded(self, row_positions, excluded=True):
        keys = {self.order[r] for r in row_positions}
        before = self._meta()
        new = (self.row_excluded | keys) if excluded else (self.row_excluded - keys)
        if excluded and len(new) >= self.n_rows:
            raise EditError("At least one sample must stay included.")
        self.row_excluded = new
        n = len(keys)
        self._commit(f"{'Exclude' if excluded else 'Include'} {n} sample{'s' * (n != 1)}", [], before)
        return n

    def set_cols_excluded(self, cols, excluded=True):
        cols = {int(c) for c in cols}
        if excluded and self.id_col in cols:
            raise EditError("The sample ID column cannot be excluded; it is not used as a variable.")
        before = self._meta()
        new = (self.col_excluded | cols) if excluded else (self.col_excluded - cols)
        if excluded:
            new.discard(self.id_col)
            if all(c in new for c in self.ref_cols):
                raise EditError("At least one reference column must stay included.")
            if all(c in new for c in self.spec_cols):
                raise EditError("At least one spectral variable must stay included.")
        self.col_excluded = new
        n = len(cols)
        self._commit(f"{'Exclude' if excluded else 'Include'} {n} column{'s' * (n != 1)}", [], before)
        return n

    def row_is_excluded(self, row_pos):
        return self.order[row_pos] in self.row_excluded

    def spec_cols_in_range(self, lo, hi):
        """Spectral column positions whose wavelength lies in [lo, hi] (either order)."""
        lo, hi = min(lo, hi), max(lo, hi)
        return [c for c, w in zip(self.spec_cols, self.wavelengths) if lo <= w <= hi]

    # ------------------------------------------------------------------ named sets
    @staticmethod
    def _clean_name(name):
        name = str(name or "").strip()
        if not name:
            raise EditError("A set needs a name.")
        return name

    def add_sample_set(self, name, row_positions, replace=True):
        name = self._clean_name(name)
        keys = {self.order[r] for r in row_positions}
        if not keys:
            raise EditError("Select the samples (rows) for the set first.")
        before = self._meta()
        self.sample_sets[name] = keys if replace or name not in self.sample_sets else self.sample_sets[name] | keys
        self._commit(f"Sample set \u201c{name}\u201d", [], before)
        return len(self.sample_sets[name])

    def add_variable_set(self, name, cols, replace=True):
        name = self._clean_name(name)
        cols = {int(c) for c in cols if self.roles[int(c)] == ROLE_SPEC}
        if not cols:
            raise EditError("A variable set needs at least one spectral column.")
        before = self._meta()
        self.variable_sets[name] = cols if replace or name not in self.variable_sets else self.variable_sets[name] | cols
        self._commit(f"Variable set \u201c{name}\u201d", [], before)
        return len(self.variable_sets[name])

    def delete_set(self, kind, name):
        before = self._meta()
        if kind == "sample":
            self.sample_sets.pop(name, None)
        else:
            self.variable_sets.pop(name, None)
            if self.variable_set_in_use == name:
                self.variable_set_in_use = None
        self._commit(f"Delete set \u201c{name}\u201d", [], before)

    def use_variable_set(self, name):
        """Model on the variables of this set only (still minus any excluded column); None = all included."""
        if name is not None and name not in self.variable_sets:
            raise EditError(f"There is no variable set \u201c{name}\u201d.")
        if name is not None and not [c for c in self.variable_sets[name] if c not in self.col_excluded]:
            raise EditError(f"Every variable in \u201c{name}\u201d is excluded.")
        before = self._meta()
        self.variable_set_in_use = name
        self._commit(f"Use variables: {name or 'all included'}", [], before)

    def set_positions(self, kind, name):
        """Display positions (rows) or column positions of a set, for selecting it in the sheet."""
        if kind == "sample":
            keys = self.sample_sets.get(name, set())
            return [i for i, k in enumerate(self.order) if k in keys]
        return sorted(self.variable_sets.get(name, set()))

    # ------------------------------------------------------------------ computed reference columns
    def is_computed(self, col):
        return col >= self.n_loaded

    def computed_formula(self, col):
        return self.computed[col - self.n_loaded]["formula"] if self.is_computed(col) else None

    def formula_inputs(self, before_col=None):
        """Column positions a formula may read: reference and metadata columns, and computed columns before
        `before_col` (all of them when None). Not the ID or spectral columns."""
        end = self.n_cols if before_col is None else before_col
        return [c for c in range(end) if self.roles[c] in (ROLE_REF, ROLE_META)]

    def _column_values(self, c):
        col = self._cols[c]
        if col.dtype == object:
            return np.array([np.nan if (n := parse_number(v)) is None else n for v in col], dtype=float)
        return col.astype(float)

    def _rebuild_computed(self):
        """Lay out the computed columns again from their formulas (after the loaded ones), with fresh values."""
        n = self.n_loaded
        del self.columns[n:], self.roles[n:], self._cols[n:]
        self.ref_cols = [c for c in self.ref_cols if c < n]
        for item in self.computed:
            c = len(self.columns)
            f = parse_formula(item["formula"], self.columns, self.formula_inputs(c))
            self.columns.append(item["name"])
            self.roles.append(ROLE_REF)
            self._cols.append(f.evaluate(self._column_values, self.n_rows))
            self.ref_cols.append(c)

    def preview_formula(self, formula, col=None):
        """Values a formula would give (in display order), for the dialog: (values, number of empty results).
        `col` is the computed column being edited (it may only read columns before it); None for a new one."""
        f = parse_formula(formula, self.columns, self.formula_inputs(col))
        vals = f.evaluate(self._column_values, self.n_rows)[self.order]
        return vals, int(np.isnan(vals).sum())

    def _check_name(self, name, col=None):
        name = str(name or "").strip()
        if not name:
            raise EditError("Give the computed column a name.")
        if any(c != col and self.columns[c].strip().lower() == name.lower() for c in range(self.n_cols)):
            raise EditError(f"There is already a column called \u201c{name}\u201d.")
        if "[" in name or "]" in name:
            raise EditError("A column name cannot contain square brackets.")
        return name

    def _users_of(self, col):
        """Computed columns whose formula reads `col`."""
        return [c for c in range(self.n_loaded, self.n_cols) if c != col and
                col in parse_formula(self.computed_formula(c), self.columns, self.formula_inputs(c)).refs]

    def add_computed_column(self, name, formula):
        """Add a computed reference column at the end of the table. Returns its column position."""
        name = self._check_name(name)
        parse_formula(formula, self.columns, self.formula_inputs())
        before = self._meta()
        self.computed.append(dict(name=name, formula=str(formula).strip()))
        self._rebuild_computed()
        self._commit(f"Add computed column \u201c{name}\u201d", [], before)
        return self.n_cols - 1

    def edit_computed_column(self, col, name, formula):
        """Change a computed column's name or formula (it may only read columns to its left)."""
        if not self.is_computed(col):
            raise EditError("Only computed columns have a formula.")
        name = self._check_name(name, col)
        parse_formula(formula, self.columns, self.formula_inputs(col))
        old = self.columns[col]
        if name != old and self._users_of(col):
            raise EditError(f"Other computed columns use \u201c{old}\u201d: change their formulas before renaming it.")
        before = self._meta()
        self.computed[col - self.n_loaded] = dict(name=name, formula=str(formula).strip())
        self._rebuild_computed()
        self._commit(f"Edit computed column \u201c{name}\u201d", [], before)

    def remove_computed_column(self, col):
        if not self.is_computed(col):
            raise EditError("Only computed columns can be removed; loaded columns can be excluded instead.")
        users = self._users_of(col)
        if users:
            raise EditError(f"\u201c{self.columns[users[0]]}\u201d uses this column: remove or change it first.")
        name = self.columns[col]
        if [c for c in self.ref_cols if c != col and c not in self.col_excluded] == []:
            raise EditError("At least one reference column must stay included.")
        before = self._meta()
        del self.computed[col - self.n_loaded]
        self.col_excluded = {c if c < col else c - 1 for c in self.col_excluded if c != col}
        self._rebuild_computed()
        self._commit(f"Remove computed column \u201c{name}\u201d", [], before)
        return name

    # ------------------------------------------------------------------ sorting and find
    def sort_by(self, col, ascending=True):
        """Sort the rows by one column (numbers numerically, text naturally; empty cells last)."""
        def sort_key(k):
            v = self.value(k, col)
            if v is None:
                return (2, 0, "")
            n = parse_number(v)
            return (0, n, "") if n is not None else (1, 0, str(v).lower())
        before = self._meta()
        filled = [k for k in self.order if self.value(k, col) is not None]
        empty = [k for k in self.order if self.value(k, col) is None]
        filled.sort(key=sort_key, reverse=not ascending)
        self.order = filled + empty
        self._commit(f"Sort by {self.columns[col]} {'ascending' if ascending else 'descending'}", [], before)

    def find(self, text, start=None, cols=None):
        """Next cell (row_pos, col) after `start` (row_pos, col) whose text contains `text` (case ignored),
        scanning row by row and wrapping around; None if there is none."""
        needle = str(text).strip().lower()
        if not needle:
            return None
        cols = list(range(self.n_cols)) if cols is None else list(cols)
        n = self.n_rows * len(cols)
        if n == 0:
            return None
        if start is None:
            idx = -1
        else:
            r, c = start
            idx = r * len(cols) + (cols.index(c) if c in cols else -1)
        for step in range(1, n + 1):
            i = (idx + step) % n
            r, c = divmod(i, len(cols))
            v = self.value(self.order[r], cols[c])
            if v is not None and needle in _fmt(v).lower():
                return r, cols[c]
        return None

    # ------------------------------------------------------------------ what the rest of the app uses
    def active_spec_cols(self):
        cols = [c for c in self.spec_cols if c not in self.col_excluded]
        if self.variable_set_in_use is not None and self.variable_set_in_use in self.variable_sets:
            chosen = self.variable_sets[self.variable_set_in_use]
            cols = [c for c in cols if c in chosen]
        return cols

    def active(self):
        """Included data in display order: dict with frame (included rows, all columns), X, y, ids, wavelengths,
        keys (row keys of X's rows), spec_index (positions of X's columns among all spectral columns),
        ref_names and spec_names."""
        keys = [k for k in self.order if k not in self.row_excluded]
        spec = self.active_spec_cols()
        refs = [c for c in self.ref_cols if c not in self.col_excluded]
        if not keys or not spec or not refs:
            raise EditError("Nothing is left to model: include at least one sample, one reference and one variable.")
        idx = np.asarray(keys, dtype=int)
        X = np.column_stack([self._cols[c][idx] for c in spec]).astype(float)
        y = np.column_stack([self._cols[c][idx] for c in refs]).astype(float)
        frame = pd.DataFrame({self.columns[c]: self._cols[c][idx] for c in range(self.n_cols)})
        frame.columns = self.columns            # keeps duplicate names, if the file had any
        ids = None
        if self.id_col is not None:
            ids = np.array([str(v).strip() for v in self._cols[self.id_col][idx]], dtype=object)
        pos = {c: i for i, c in enumerate(self.spec_cols)}
        return dict(frame=frame, X=X, y=y, ids=ids, keys=keys, spec_index=[pos[c] for c in spec],
                    wavelengths=self.wavelengths[[pos[c] for c in spec]], ref_names=[self.columns[c] for c in refs],
                    spec_names=[self.columns[c] for c in spec])

    def excluded_spectra(self):
        """(X, wavelengths) of the excluded rows over the active variables, for drawing them greyed out."""
        keys = [k for k in self.order if k in self.row_excluded]
        spec = self.active_spec_cols()
        if not keys or not spec:
            return None, None
        idx = np.asarray(keys, dtype=int)
        pos = {c: i for i, c in enumerate(self.spec_cols)}
        return (np.column_stack([self._cols[c][idx] for c in spec]).astype(float),
                self.wavelengths[[pos[c] for c in spec]])

    def missing_cells(self):
        """Number of empty numeric cells in the included data (a model cannot use them)."""
        a = self.active()
        return int(np.isnan(a["X"]).sum() + np.isnan(a["y"]).sum())

    def set_mask(self, name, keys):
        """Boolean mask over `keys` (rows of the active data) for membership of a sample set."""
        members = self.sample_sets.get(name)
        if members is None:
            raise EditError(f"There is no sample set \u201c{name}\u201d.")
        return np.array([k in members for k in keys], dtype=bool)

    def summary(self):
        n_ex_r = len(self.row_excluded)
        ref_ex = len([c for c in self.col_excluded if self.roles[c] == ROLE_REF])
        parts = [f"{self.n_rows - n_ex_r} of {self.n_rows} samples included",
                 f"{len(self.active_spec_cols())} of {len(self.spec_cols)} variables in use"]
        if ref_ex:
            parts.append(f"{len(self.ref_cols) - ref_ex} of {len(self.ref_cols)} references")
        if self.computed:
            parts.append(f"{len(self.computed)} computed column{'s' * (len(self.computed) != 1)}")
        if self.variable_set_in_use:
            parts.append(f"variable set \u201c{self.variable_set_in_use}\u201d")
        return "  \u00b7  ".join(parts)


def _same(a, b):
    if a is None or b is None:
        return a is None and b is None
    try:
        if isinstance(a, (float, np.floating)) and isinstance(b, (float, np.floating)):
            return (math.isnan(a) and math.isnan(b)) or a == b
    except TypeError:
        pass
    return type(a) is type(b) and a == b


def from_load_settings(frame, start_ref, end_ref, start_spec, end_spec, sid_col=0, wavelengths=None):
    """EditableDataset from the Load data page's 1-based column fields."""
    ref_cols = list(range(start_ref - 1, end_ref))
    spec_cols = list(range(start_spec - 1, end_spec))
    overlap = set(ref_cols) & set(spec_cols)
    if overlap:
        raise EditError("The reference and spectrum columns overlap.")
    id_col = sid_col - 1 if sid_col and sid_col > 0 else None
    if id_col is not None and id_col in set(ref_cols) | set(spec_cols):
        id_col = None
    return EditableDataset(frame, ref_cols, spec_cols, id_col, wavelengths)
