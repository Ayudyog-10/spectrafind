# ui/data_editor.py
# ═══════════════════════════════════════════════════════════════
# DataEditorMixin: the "Data editor" sub-tab of the Load data page.
# An editable spreadsheet of the loaded table (tksheet, MIT licence) over core/data_editor.py:
# paste from Excel, copy out, numeric checks in reference and spectral columns, exclude/include samples and
# variables (greyed out, never deleted), named sample and variable sets, computed reference columns, sort, find,
# undo/redo.
# Every change rebuilds the data the rest of SpectraFind reads and redraws the spectra plot.
# This module is outside ui/tabs on purpose: it uses the theme tokens directly, not the legacy colour remapping.
# ═══════════════════════════════════════════════════════════════

import sys
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

import numpy as np

from core import data_editor as de
from core import processing as pr
from ui import theme as T

try:
    from tksheet import Sheet
except ImportError:                                   # the editor is optional: the rest of the app still works
    Sheet = None

MOD = "Command" if sys.platform == "darwin" else "Control"
EXCLUDED_PLOT = "#B8BECC"                             # plots use the light palette in both modes (theme.matplotlib_style)


def _sheet_colours():
    sel = dict(bg=T.BRAND_TINT, fg=T.INK, border=T.BRAND)
    return dict(
        table_bg=T.SURFACE, table_fg=T.INK, table_grid_fg=T.LINE,
        header_bg=T.RAISED, header_fg=T.MUTE, header_grid_fg=T.LINE, header_border_fg=T.LINE,
        index_bg=T.RAISED, index_fg=T.MUTE, index_grid_fg=T.LINE, index_border_fg=T.LINE,
        top_left_bg=T.RAISED, top_left_fg=T.LINE, top_left_fg_highlight=T.MUTE,
        table_selected_cells_bg=sel["bg"], table_selected_cells_fg=sel["fg"], table_selected_cells_border_fg=sel["border"],
        table_selected_rows_bg=sel["bg"], table_selected_rows_fg=sel["fg"], table_selected_rows_border_fg=sel["border"],
        table_selected_columns_bg=sel["bg"], table_selected_columns_fg=sel["fg"],
        table_selected_columns_border_fg=sel["border"], table_selected_box_cells_fg=T.BRAND,
        table_selected_box_rows_fg=T.BRAND, table_selected_box_columns_fg=T.BRAND,
        header_selected_cells_bg=T.BRAND_TINT, header_selected_cells_fg=T.INK,
        index_selected_cells_bg=T.BRAND_TINT, index_selected_cells_fg=T.INK,
        header_selected_columns_bg=T.BRAND, header_selected_columns_fg="#FFFFFF",
        index_selected_rows_bg=T.BRAND, index_selected_rows_fg="#FFFFFF",
        table_editor_bg=T.SURFACE, table_editor_fg=T.INK, table_editor_select_bg=T.BRAND_TINT,
        table_editor_select_fg=T.INK, header_editor_bg=T.SURFACE, header_editor_fg=T.INK,
        index_editor_bg=T.SURFACE, index_editor_fg=T.INK,
        popup_menu_bg=T.SURFACE, popup_menu_fg=T.INK, popup_menu_highlight_bg=T.BRAND_TINT,
        popup_menu_highlight_fg=T.INK, resizing_line_fg=T.MUTE, drag_and_drop_bg=T.BRAND, outline_color=T.LINE,
        vertical_scroll_background=T.RAISED, horizontal_scroll_background=T.RAISED,
        vertical_scroll_troughcolor=T.SURFACE, horizontal_scroll_troughcolor=T.SURFACE,
        vertical_scroll_lightcolor=T.RAISED, horizontal_scroll_lightcolor=T.RAISED,
        vertical_scroll_darkcolor=T.LINE, horizontal_scroll_darkcolor=T.LINE,
        vertical_scroll_bordercolor=T.SURFACE, horizontal_scroll_bordercolor=T.SURFACE,
        vertical_scroll_active_bg=T.DOT, horizontal_scroll_active_bg=T.DOT,
        vertical_scroll_not_active_bg=T.LINE, horizontal_scroll_not_active_bg=T.LINE,
        vertical_scroll_pressed_bg=T.MUTE, horizontal_scroll_pressed_bg=T.MUTE,
        vertical_scroll_active_fg=T.DOT, horizontal_scroll_active_fg=T.DOT,
        vertical_scroll_not_active_fg=T.LINE, horizontal_scroll_not_active_fg=T.LINE,
        vertical_scroll_pressed_fg=T.MUTE, horizontal_scroll_pressed_fg=T.MUTE,
    )


def _cell_text(v):
    if v is None:
        return ""
    if isinstance(v, (float, np.floating)):
        return f"{v:.6g}"
    return str(v)


class DataEditorMixin:
    """Provides the Data editor sub-tab and the hooks the Load data and Build model pages call."""

    # ------------------------------------------------------------------ build
    def create_data_editor_subtab(self, notebook, after=None):
        self.data_editor = None                        # core.data_editor.EditableDataset once data is loaded
        self.editor_row_keys = None                    # row keys of input_data's rows (for sample sets)
        self._editor_plot_job = None
        self._editor_refused = 0
        self._editor_refused_computed = 0
        self._editor_find_text = ""
        tab = tk.Frame(notebook, bg=T.SURFACE)
        if after is not None:
            notebook.insert(notebook.index(after) + 1, tab, text="   Data editor   ")
        else:
            notebook.add(tab, text="   Data editor   ")
        self.tab_data_editor = tab
        if Sheet is None:
            tk.Label(tab, text="The data editor needs the tksheet package (pip install tksheet).", bg=T.SURFACE,
                     fg=T.MUTE, font=T.font(10)).pack(padx=16, pady=16, anchor="w")
            return

        bar = tk.Frame(tab, bg=T.SURFACE)
        bar.pack(fill="x", padx=10, pady=(10, 4))

        def button(parent, text, cmd, kind="secondary"):
            b = T.FlatButton(parent, text=text, command=cmd, kind=kind, font=T.font(9, "bold"), padx=6, pady=3)
            b.pack(side="left", padx=(0, 4))
            return b

        def gap(parent):
            tk.Frame(parent, bg=T.LINE, width=1, height=20).pack(side="left", padx=6)

        # row 1: undo/redo, exclusions
        r1 = tk.Frame(bar, bg=T.SURFACE)
        r1.pack(fill="x", pady=(0, 4))
        self._ed_undo_btn = button(r1, "Undo", self.editor_undo)
        self._ed_redo_btn = button(r1, "Redo", self.editor_redo)
        gap(r1)
        button(r1, "Exclude samples", lambda: self.editor_exclude("rows", True))
        button(r1, "Include samples", lambda: self.editor_exclude("rows", False))
        button(r1, "Exclude variables", lambda: self.editor_exclude("cols", True))
        button(r1, "Include variables", lambda: self.editor_exclude("cols", False))

        # row 2: sort and find
        r2 = tk.Frame(bar, bg=T.SURFACE)
        r2.pack(fill="x", pady=(0, 4))
        tk.Label(r2, text="Sort by", bg=T.SURFACE, fg=T.MUTE, font=T.font(9)).pack(side="left", padx=(0, 4))
        self._ed_sort_var = tk.StringVar()
        self._ed_sort_box = ttk.Combobox(r2, textvariable=self._ed_sort_var, state="readonly", width=14)
        self._ed_sort_box.pack(side="left", padx=(0, 4))
        button(r2, "A→Z", lambda: self.editor_sort(True))
        button(r2, "Z→A", lambda: self.editor_sort(False))
        gap(r2)
        tk.Label(r2, text="Find", bg=T.SURFACE, fg=T.MUTE, font=T.font(9)).pack(side="left", padx=(0, 4))
        self._ed_find_var = tk.StringVar()
        find = tk.Entry(r2, textvariable=self._ed_find_var, width=10, bg=T.SURFACE, fg=T.INK, insertbackground=T.INK,
                        relief="flat", highlightthickness=1, highlightbackground=T.LINE, highlightcolor=T.BRAND,
                        font=T.font(10))
        find.pack(side="left", padx=(0, 4), ipady=2)
        find.bind("<Return>", lambda e: self.editor_find())
        self._ed_find_entry = find
        button(r2, "Next", self.editor_find)
        gap(r2)
        button(r2, "ƒ Computed…", self.editor_computed_column)

        # row 3: named sets
        r3 = tk.Frame(bar, bg=T.SURFACE)
        r3.pack(fill="x")
        tk.Label(r3, text="Sets", bg=T.SURFACE, fg=T.MUTE, font=T.font(9)).pack(side="left", padx=(0, 4))
        self._ed_set_var = tk.StringVar()
        self._ed_set_box = ttk.Combobox(r3, textvariable=self._ed_set_var, state="readonly", width=15)
        self._ed_set_box.pack(side="left", padx=(0, 4))
        button(r3, "Select", self.editor_select_set)
        button(r3, "Delete", self.editor_delete_set)
        gap(r3)
        button(r3, "New sample set…", self.editor_new_sample_set)
        button(r3, "New variable set…", self.editor_new_variable_set)

        # the sheet
        holder = tk.Frame(tab, bg=T.SURFACE, highlightthickness=1, highlightbackground=T.LINE)
        holder.pack(fill="both", expand=True, padx=10, pady=(4, 4))
        self.editor_sheet = Sheet(holder, data=[[]], show_top_left=True, default_column_width=90,
                                  default_row_index_width=56, header_font=(T.UI_FAMILY, 9, "bold"),
                                  font=(T.UI_FAMILY, 10, "normal"), index_font=(T.UI_FAMILY, 9, "normal"),
                                  popup_menu_font=(T.UI_FAMILY, 10, "normal"), outline_thickness=0,
                                  paste_can_expand_x=False, paste_can_expand_y=False, frame_bg=T.SURFACE,
                                  **_sheet_colours())
        self.editor_sheet.pack(fill="both", expand=True)
        self.editor_sheet.enable_bindings("single_select", "drag_select", "row_select", "column_select",
                                          "column_width_resize", "double_click_column_resize", "row_height_resize",
                                          "arrowkeys", "select_all", "right_click_popup_menu", "rc_select",
                                          "edit_cell", "delete")
        self.editor_sheet.edit_validation(self._editor_validate)
        self.editor_sheet.bind("<<SheetModified>>", self._editor_sheet_modified)
        self.editor_sheet.bind("<<SheetSelect>>", self._editor_selected, add="+")
        s = self.editor_sheet
        for label, fn in (("Copy", self.editor_copy), ("Copy with headers", lambda: self.editor_copy(True)),
                          ("Paste", self.editor_paste), (None, None),
                          ("Exclude samples", lambda: self.editor_exclude("rows", True)),
                          ("Include samples", lambda: self.editor_exclude("rows", False)),
                          ("Exclude variables", lambda: self.editor_exclude("cols", True)),
                          ("Include variables", lambda: self.editor_exclude("cols", False)), (None, None),
                          ("Sort A→Z by this column", lambda: self.editor_sort(True, from_selection=True)),
                          ("Sort Z→A by this column", lambda: self.editor_sort(False, from_selection=True)), (None, None),
                          ("New sample set from selection…", self.editor_new_sample_set),
                          ("New variable set from selection…", self.editor_new_variable_set), (None, None),
                          ("New or edit computed column…", self.editor_computed_column)):
            if label is not None:
                s.popup_menu_add_command(label, fn)
        for w in (s.MT, s.RI, s.CH, s.TL):
            for seq, fn in ((f"<{MOD}-c>", lambda e: self.editor_copy()), (f"<{MOD}-v>", lambda e: self.editor_paste()),
                            (f"<{MOD}-z>", lambda e: self.editor_undo()), (f"<{MOD}-y>", lambda e: self.editor_redo()),
                            (f"<{MOD}-Shift-z>", lambda e: self.editor_redo()),
                            (f"<{MOD}-Shift-Z>", lambda e: self.editor_redo()),
                            (f"<{MOD}-f>", lambda e: self._ed_find_entry.focus_set())):
                try:
                    w.bind(seq, lambda e, f=fn: (f(e), "break")[1], add="+")
                except tk.TclError:
                    pass

        # legend and status
        foot = tk.Frame(tab, bg=T.SURFACE)
        foot.pack(fill="x", padx=10, pady=(0, 4))
        for text, bg, fg in (("ID", T.WARN_TINT, T.WARN_TEXT), ("Reference", T.BRAND_TINT, T.BRAND_TEXT),
                             ("ƒ Computed", T.OK_TINT, T.OK), ("Excluded", T.RAISED, T.DISABLED)):
            tk.Label(foot, text=f" {text} ", bg=bg, fg=fg, font=T.font(8, "bold"), padx=4).pack(side="left", padx=(0, 4))
        self._ed_status = tk.Label(tab, text="Load data to edit it here.", bg=T.SURFACE, fg=T.MUTE, font=T.font(9),
                                   anchor="w", justify="left")
        self._ed_status.pack(fill="x", padx=10, pady=(0, 8))
        tab.bind("<Configure>", lambda e: self._ed_status.configure(wraplength=max(200, e.width - 24)), add="+")
        self._editor_buttons()

    # ------------------------------------------------------------------ load / show
    def editor_reset_from_load(self, start_ref, end_ref, start_spec, end_spec, sid_col):
        """Called by load_data: the editor now shows the newly loaded table (and its undo history starts again)."""
        if not hasattr(self, "editor_sheet"):
            return
        try:
            self.data_editor = de.from_load_settings(self.data, start_ref, end_ref, start_spec, end_spec, sid_col,
                                                     self.wavelengths)
        except de.EditError as e:
            self.data_editor = None
            self._editor_status(f"The data editor is off for this table: {e}")
            return
        self.editor_row_keys = list(range(self.data_editor.n_rows))
        self._editor_render(full=True)
        self._editor_status("Loaded. Edit cells, paste from Excel, or exclude samples and variables.")

    def _editor_render(self, full=False):
        ds, s = self.data_editor, self.editor_sheet
        if ds is None:
            return
        rows = [[_cell_text(v) for v in r] for r in ds.display_rows()]
        full = full or s.get_total_columns() != ds.n_cols
        if full:
            s.headers([f"ƒ {c}" if ds.is_computed(i) else str(c) for i, c in enumerate(ds.columns)], redraw=False)
            s.set_sheet_data(rows, reset_col_positions=True, reset_row_positions=True, redraw=False)
            s.set_column_widths([110 if ds.roles[c] != de.ROLE_SPEC else 82 for c in range(ds.n_cols)])
            names = [ds.columns[c] for c in range(ds.n_cols) if ds.roles[c] != de.ROLE_SPEC]
            self._ed_sort_box.configure(values=names)
            if names and self._ed_sort_var.get() not in names:
                self._ed_sort_var.set(names[0])
        else:
            s.set_sheet_data(rows, reset_col_positions=False, reset_row_positions=False, redraw=False)
        s.row_index([str(k + 1) for k in ds.order], redraw=False)
        s.dehighlight_all(redraw=False)
        for c in range(ds.n_cols):
            if ds.is_computed(c):
                s.highlight_cells(column=c, canvas="header", bg=T.OK_TINT, fg=T.OK, redraw=False)
            elif ds.roles[c] == de.ROLE_REF:
                s.highlight_cells(column=c, canvas="header", bg=T.BRAND_TINT, fg=T.BRAND_TEXT, redraw=False)
            elif ds.roles[c] == de.ROLE_ID:
                s.highlight_cells(column=c, canvas="header", bg=T.WARN_TINT, fg=T.WARN_TEXT, redraw=False)
        ex_cols = sorted(ds.col_excluded)
        if ex_cols:
            s.highlight_columns(ex_cols, bg=T.RAISED, fg=T.DISABLED, highlight_header=True, redraw=False)
        ex_rows = [i for i, k in enumerate(ds.order) if k in ds.row_excluded]
        if ex_rows:
            s.highlight_rows(ex_rows, bg=T.RAISED, fg=T.DISABLED, highlight_index=True, redraw=False)
        s.refresh()
        self._editor_sets_box()
        self._editor_buttons()

    def _editor_buttons(self):
        ds = getattr(self, "data_editor", None)
        self._ed_undo_btn.configure(state="normal" if ds is not None and ds.can_undo() else "disabled")
        self._ed_redo_btn.configure(state="normal" if ds is not None and ds.can_redo() else "disabled")

    def _editor_sets_box(self):
        ds = self.data_editor
        items = [f"Samples · {n} ({len(v)})" for n, v in ds.sample_sets.items()]
        items += [f"Variables · {n} ({len(v)})" for n, v in ds.variable_sets.items()]
        self._ed_set_box.configure(values=items)
        if self._ed_set_var.get() not in items:
            self._ed_set_var.set(items[-1] if items else "")

    def _editor_status(self, msg=None):
        ds = getattr(self, "data_editor", None)
        parts = [ds.summary()] if ds is not None else []
        if msg:
            parts.append(msg)
        self._ed_status.configure(text="   ".join(parts))

    # ------------------------------------------------------------------ applying a change
    def _editor_guard(self):
        """True if the working data may be rebuilt from the raw values (asks when preprocessing would be lost)."""
        status = str(getattr(self, "data_status", "RAW"))
        if status.startswith("RAW"):
            return True
        return messagebox.askyesno(
            "Data editor",
            f"The working data has been processed ({status}).\n\nChanging the table rebuilds the working data from the "
            "raw values with your edits, so the preprocessing must be applied again afterwards.\n\nContinue?")

    def _editor_change(self, fn, *args, **kw):
        """Run one model change: guard, apply, show, push to the app. Returns fn's result or None."""
        ds = self.data_editor
        if ds is None:
            self._editor_status("Load data first.")
            return None
        if not self._editor_guard():
            self._editor_render()
            return None
        rev = ds.revision
        try:
            out = fn(*args, **kw)
        except de.EditError as e:
            self._editor_render()
            self._editor_status(str(e))
            return None
        if ds.revision != rev:
            self._editor_render()
            self._editor_push()
        return out

    def _editor_push(self):
        """Rebuild what the rest of SpectraFind reads (the frame, X, y, sample IDs, wavelengths) from the included
        data, then redraw the spectra plot."""
        ds = self.data_editor
        try:
            a = ds.active()
        except de.EditError as e:
            self._editor_status(str(e))
            return
        self.data = a["frame"]
        self.input_data = a["X"]
        self.reference_values = a["y"]
        self.sample_ids = a["ids"]
        self.wavelengths = np.asarray(a["wavelengths"], dtype=float)
        self.editor_row_keys = list(a["keys"])
        self.original_input_data = self.input_data.copy()
        self.original_reference_values = self.reference_values.copy()
        self.original_sample_ids = None if self.sample_ids is None else self.sample_ids.copy()
        self.original_wavelengths = self.wavelengths.copy()
        self.raw_spectral_headers = list(a["spec_names"])
        # the recipe starts from the full raw spectrum, so a saved model selects the same variables on new spectra
        self.recipe = pr.new_recipe(len(ds.spec_cols))
        if len(a["spec_index"]) != len(ds.spec_cols):
            self.recipe["steps"].append({"op": "select_columns", "indices": [int(i) for i in a["spec_index"]]})
        self.data_status = "RAW (edited)"
        if hasattr(self, "data_status_text"):
            self.data_status_text.config(state="normal")
            self.data_status_text.delete("1.0", "end")
            self.data_status_text.insert("1.0", self.data_status)
            self.data_status_text.config(state="disabled")
        missing = int(np.isnan(self.input_data).sum() + np.isnan(self.reference_values).sum())
        self._editor_status(f"{missing} empty numeric cell(s) in the included data: fill or exclude them before "
                            "modelling." if missing else None)
        self._editor_schedule_plot()

    def _editor_schedule_plot(self):
        if self._editor_plot_job is not None:
            try:
                self.root.after_cancel(self._editor_plot_job)
            except tk.TclError:
                pass
        self._editor_plot_job = self.root.after(120, self._editor_plot)

    def _editor_plot(self):
        self._editor_plot_job = None
        if not hasattr(self, "ax_load_data") or self.input_data is None:
            return
        if np.isnan(self.input_data).any():
            return                                        # plot_data cannot scale an axis over empty cells
        self.plot_data(plot_source="edited")
        Xe, wl = self.data_editor.excluded_spectra() if self.data_editor is not None else (None, None)
        if Xe is not None and len(wl) == Xe.shape[1]:
            self.ax_load_data.plot(wl, Xe.T, color=EXCLUDED_PLOT, linewidth=0.8, linestyle="--", zorder=0)
            self.canvas_load_data.draw_idle()

    # ------------------------------------------------------------------ sheet events
    def _editor_validate(self, event):
        ds = self.data_editor
        if ds is None:
            return None
        ok, v = ds.check(event["column"], event["value"])
        if not ok:
            self._editor_refused_computed += ds.is_computed(event["column"])
            self._editor_refused += 1
            if self._editor_refused == 1:
                self.root.after_idle(self._editor_report_refused)
            return None
        return _cell_text(v)

    def _editor_report_refused(self):
        n, self._editor_refused = self._editor_refused, 0
        nc, self._editor_refused_computed = self._editor_refused_computed, 0
        if nc and nc == n:
            self._editor_status("Computed cells come from their column's formula and cannot be typed into: use "
                                "ƒ Computed… to change the formula.")
        elif n:
            self._editor_status(f"{n} value(s) refused: reference and spectral cells take numbers only, and sample "
                                "IDs cannot be empty.")

    def _editor_sheet_modified(self, event):
        """A typed edit or Delete in the sheet: move the new values into the model as one undoable step."""
        ds = self.data_editor
        if ds is None:
            return
        cells = (event.get("cells") or {}).get("table") or {}
        changes = [(r, c, self.editor_sheet.get_cell_data(r, c)) for (r, c) in cells]
        if not changes:
            return
        label = "Clear cells" if event.get("eventname") == "delete" else "Edit cell" if len(changes) == 1 else "Edit cells"
        self.root.after_idle(lambda: self._editor_change(ds.set_cells, changes, label))

    # ------------------------------------------------------------------ selection
    def _sel_rows(self):
        return sorted(self.editor_sheet.get_selected_rows(get_cells_as_rows=True))

    def _sel_cols(self):
        return sorted(self.editor_sheet.get_selected_columns(get_cells_as_columns=True))

    # ------------------------------------------------------------------ actions
    def editor_copy(self, header=False):
        ds = self.data_editor
        rows, cols = self._sel_rows(), self._sel_cols()
        if ds is None or not rows or not cols:
            return
        cells = set(self.editor_sheet.get_selected_cells(get_rows=True, get_columns=True))
        rows = sorted({r for r, _ in cells}) or rows
        cols = sorted({c for _, c in cells}) or cols
        self.root.clipboard_clear()
        self.root.clipboard_append(ds.copy_text(rows, cols, header=header))
        self._editor_status(f"Copied {len(rows)} × {len(cols)} cells (full precision).")

    def editor_paste(self):
        ds = self.data_editor
        if ds is None:
            return
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            self._editor_status("The clipboard is empty.")
            return
        cur = self.editor_sheet.get_currently_selected()
        if not cur:
            self._editor_status("Click the cell where the pasted block should start.")
            return
        r0, c0 = cur.row, cur.column
        out = self._editor_change(ds.paste, r0, c0, text)
        if out is None:
            return
        changed, refused, clipped = out
        msg = [f"Pasted {changed} cell(s)."]
        if refused:
            msg.append(f"{len(refused)} refused (not a number, an empty sample ID, or a computed cell).")
        if clipped:
            msg.append(f"{clipped} fell outside the table and were left out: pasting never adds rows or columns.")
        self._editor_status(" ".join(msg))

    def editor_undo(self):
        ds = self.data_editor
        if ds is not None and ds.can_undo():
            label = self._editor_change(ds.undo)
            if label:
                self._editor_status(f"Undid: {label}.")

    def editor_redo(self):
        ds = self.data_editor
        if ds is not None and ds.can_redo():
            label = self._editor_change(ds.redo)
            if label:
                self._editor_status(f"Redid: {label}.")

    def editor_exclude(self, what, excluded):
        ds = self.data_editor
        if ds is None:
            return
        if what == "rows":
            rows = self._sel_rows()
            if not rows:
                self._editor_status("Select the samples (rows) first: click a row number, or any cell in the row.")
                return
            n = self._editor_change(ds.set_rows_excluded, rows, excluded)
            noun = "sample"
        else:
            cols = self._sel_cols()
            if excluded:
                cols = [c for c in cols if c != ds.id_col]
            if not cols:
                self._editor_status("Select the variables (columns) first: click a column header, or any cell in it.")
                return
            n = self._editor_change(ds.set_cols_excluded, cols, excluded)
            noun = "column"
        if n:
            self._editor_status(f"{'Excluded' if excluded else 'Included'} {n} {noun}{'s' * (n != 1)}.")

    def editor_sort(self, ascending, from_selection=False):
        ds = self.data_editor
        if ds is None:
            return
        if from_selection:
            cols = self._sel_cols()
            if not cols:
                return
            col = cols[0]
        else:
            name = self._ed_sort_var.get()
            cands = [c for c in range(ds.n_cols) if ds.columns[c] == name and ds.roles[c] != de.ROLE_SPEC]
            if not cands:
                return
            col = cands[0]
        self._editor_change(ds.sort_by, col, ascending)

    def editor_find(self):
        ds = self.data_editor
        if ds is None:
            return
        text = self._ed_find_var.get()
        cur = self.editor_sheet.get_currently_selected()
        start = (cur.row, cur.column) if cur and text == self._editor_find_text else None
        self._editor_find_text = text
        hit = ds.find(text, start=start)
        if hit is None:
            self._editor_status(f"\u201c{text}\u201d was not found." if text.strip() else "Type the text to find.")
            return
        r, c = hit
        self.editor_sheet.see(r, c)
        self.editor_sheet.select_cell(r, c)
        self._editor_status(f"Found in row {ds.key_at(r) + 1}, column {ds.columns[c]}.")

    def _editor_chosen_set(self):
        v = self._ed_set_var.get()
        if " · " not in v:
            return None, None
        kind, rest = v.split(" · ", 1)
        return ("sample" if kind == "Samples" else "variable"), rest.rsplit(" (", 1)[0]

    def editor_select_set(self):
        ds = self.data_editor
        kind, name = self._editor_chosen_set()
        if ds is None or name is None:
            return
        pos = ds.set_positions(kind, name)
        s = self.editor_sheet
        s.deselect("all", redraw=False)
        for p in pos:
            (s.add_row_selection if kind == "sample" else s.add_column_selection)(p, redraw=False)
        if pos:
            s.see(pos[0] if kind == "sample" else 0, 0 if kind == "sample" else pos[0])
        s.refresh()
        self._editor_status(f"Selected the {len(pos)} {'samples' if kind == 'sample' else 'variables'} of "
                            f"\u201c{name}\u201d.")

    def editor_delete_set(self):
        ds = self.data_editor
        kind, name = self._editor_chosen_set()
        if ds is None or name is None:
            return
        self._editor_change(ds.delete_set, kind, name)
        self._editor_status(f"Deleted the set \u201c{name}\u201d (Undo brings it back).")

    def editor_new_sample_set(self):
        ds = self.data_editor
        if ds is None:
            return
        rows = self._sel_rows()
        if not rows:
            self._editor_status("Select the samples (rows) for the set first.")
            return
        name = simpledialog.askstring("New sample set", f"Name for a set of the {len(rows)} selected sample(s), "
                                      "e.g. calibration or test.\nAn existing name is replaced.", parent=self.root)
        if name is None:
            return
        n = self._editor_change(ds.add_sample_set, name, rows)
        if n:
            self._editor_status(f"Sample set \u201c{name.strip()}\u201d: {n} samples. Choose it as the test set on "
                                "the Build model page.")

    def editor_new_variable_set(self):
        ds = self.data_editor
        if ds is None:
            return
        cols = [c for c in self._sel_cols() if ds.roles[c] == de.ROLE_SPEC]
        wl = dict(zip(ds.spec_cols, ds.wavelengths))
        lo, hi = (min(wl[c] for c in cols), max(wl[c] for c in cols)) if cols else (ds.wavelengths.min(), ds.wavelengths.max())
        res = self._ask_variable_set(lo, hi)
        if res is None:
            return
        name, lo, hi = res
        chosen = ds.spec_cols_in_range(lo, hi)
        if not chosen:
            self._editor_status(f"No spectral variable lies between {lo:g} and {hi:g}.")
            return
        n = self._editor_change(ds.add_variable_set, name, chosen)
        if n:
            self._editor_status(f"Variable set \u201c{name}\u201d: {n} variables ({lo:g} to {hi:g}). Choose it under "
                                "Variables on the Build model page.")

    def _ask_variable_set(self, lo, hi):
        """Small themed dialog: name and wavelength range. Returns (name, lo, hi) or None."""
        win = tk.Toplevel(self.root, bg=T.SURFACE)
        win.title("New variable set")
        win.transient(self.root)
        win.resizable(False, False)
        out = {}
        tk.Label(win, text="A named range of spectral variables (a wavelength region).", bg=T.SURFACE, fg=T.MUTE,
                 font=T.font(9)).grid(row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(12, 8))
        vars_ = {}
        for i, (key, label, val) in enumerate((("name", "Name", "region"), ("lo", "From", f"{lo:g}"),
                                               ("hi", "To", f"{hi:g}"))):
            tk.Label(win, text=label, bg=T.SURFACE, fg=T.INK, font=T.font(10)).grid(row=i + 1, column=0, sticky="w",
                                                                                   padx=(14, 8), pady=3)
            v = tk.StringVar(value=val)
            tk.Entry(win, textvariable=v, width=18, bg=T.SURFACE, fg=T.INK, insertbackground=T.INK, relief="flat",
                     highlightthickness=1, highlightbackground=T.LINE, highlightcolor=T.BRAND,
                     font=T.font(10)).grid(row=i + 1, column=1, sticky="ew", padx=(0, 14), pady=3, ipady=2)
            vars_[key] = v
        msg = tk.Label(win, text="", bg=T.SURFACE, fg=T.BAD, font=T.font(9))
        msg.grid(row=4, column=0, columnspan=2, sticky="w", padx=14)

        def ok():
            lo_, hi_ = de.parse_number(vars_["lo"].get()), de.parse_number(vars_["hi"].get())
            if not vars_["name"].get().strip():
                msg.configure(text="Give the set a name.")
                return
            if lo_ is None or hi_ is None:
                msg.configure(text="From and To must be numbers.")
                return
            out["v"] = (vars_["name"].get().strip(), lo_, hi_)
            win.destroy()

        btns = tk.Frame(win, bg=T.SURFACE)
        btns.grid(row=5, column=0, columnspan=2, sticky="e", padx=14, pady=(6, 12))
        T.FlatButton(btns, text="Cancel", kind="secondary", command=win.destroy).pack(side="left", padx=(0, 6))
        T.FlatButton(btns, text="Create set", kind="primary", command=ok).pack(side="left")
        win.bind("<Return>", lambda e: ok())
        win.bind("<Escape>", lambda e: win.destroy())
        win.grab_set()
        self._ed_dialog = win
        self.root.wait_window(win)
        return out.get("v")

    # ------------------------------------------------------------------ computed reference columns
    def _editor_selected(self, event=None):
        """Clicking a computed column shows its formula in the status line."""
        ds = self.data_editor
        if ds is None:
            return
        cur = self.editor_sheet.get_currently_selected()
        if cur and cur.column is not None and 0 <= cur.column < ds.n_cols and ds.is_computed(cur.column):
            self._editor_status(f"\u201c{ds.columns[cur.column]}\u201d = {ds.computed_formula(cur.column)}   "
                                "(ƒ Computed… changes or removes it)")

    def editor_computed_column(self):
        """New computed reference column, or edit/remove the selected one."""
        ds = self.data_editor
        if ds is None:
            self._editor_status("Load data first.")
            return
        cols = [c for c in self._sel_cols() if ds.is_computed(c)]
        col = cols[0] if cols else None
        res = self._ask_computed_column(col)
        if res is None:
            return
        action, name, formula = res
        if action == "remove":
            if self._editor_change(ds.remove_computed_column, col):
                self._editor_status(f"Removed the computed column \u201c{name}\u201d (Undo brings it back).")
        elif col is None:
            c = self._editor_change(ds.add_computed_column, name, formula)
            if c is not None:
                self.editor_sheet.see(0, c)
                self.editor_sheet.select_column(c)
                self._editor_status(f"Added \u201c{name}\u201d = {formula}. It is a reference column: models now "
                                    f"predict it too (Reference {ds.ref_cols.index(c) + 1}). Exclude the columns you "
                                    "do not want to model.")
        else:
            before = ds.revision
            self._editor_change(ds.edit_computed_column, col, name, formula)
            if ds.revision != before:
                self._editor_status(f"Changed \u201c{name}\u201d = {formula}.")

    def _ask_computed_column(self, col=None):
        """Themed dialog: name and formula, with the usable columns and a live preview.
        Returns ("save" | "remove", name, formula) or None."""
        ds = self.data_editor
        editing = col is not None
        win = tk.Toplevel(self.root, bg=T.SURFACE)
        win.title("Edit computed column" if editing else "New computed column")
        win.transient(self.root)
        win.resizable(False, False)
        out = {}
        pad = dict(padx=14)

        tk.Label(win, text="A reference column worked out from other columns. It is added as a reference, "
                           "so models predict it.", bg=T.SURFACE, fg=T.MUTE, font=T.font(9), wraplength=460,
                 justify="left").grid(row=0, column=0, columnspan=2, sticky="w", pady=(12, 8), **pad)

        def entry(row, label, value, width):
            tk.Label(win, text=label, bg=T.SURFACE, fg=T.INK, font=T.font(10)).grid(row=row, column=0, sticky="w",
                                                                                   padx=(14, 8), pady=3)
            v = tk.StringVar(value=value)
            e = tk.Entry(win, textvariable=v, width=width, bg=T.SURFACE, fg=T.INK, insertbackground=T.INK,
                         relief="flat", highlightthickness=1, highlightbackground=T.LINE, highlightcolor=T.BRAND,
                         font=T.font(10))
            e.grid(row=row, column=1, sticky="ew", padx=(0, 14), pady=3, ipady=2)
            return v, e

        name_var, _ = entry(1, "Name", ds.columns[col] if editing else "", 40)
        formula_var, formula_entry = entry(2, "Formula", ds.computed_formula(col) if editing else "", 40)

        tk.Label(win, text="Columns you can use (double-click to insert)", bg=T.SURFACE, fg=T.MUTE,
                 font=T.font(9)).grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 2), **pad)
        inputs = ds.formula_inputs(col)
        lb = tk.Listbox(win, height=min(6, max(3, len(inputs))), bg=T.SURFACE, fg=T.INK, selectbackground=T.BRAND_TINT,
                        selectforeground=T.INK, highlightthickness=1, highlightbackground=T.LINE,
                        highlightcolor=T.BRAND, relief="flat", font=T.font(10), activestyle="none")
        for c in inputs:
            kind = "computed" if ds.is_computed(c) else "reference" if ds.roles[c] == de.ROLE_REF else "metadata"
            lb.insert("end", f"[{ds.columns[c]}]   {kind}, column {c + 1}")
        lb.grid(row=4, column=0, columnspan=2, sticky="ew", **pad)

        def insert(_e=None):
            sel = lb.curselection()
            if sel:
                formula_entry.insert("insert", f"[{ds.columns[inputs[sel[0]]]}]")
                formula_entry.focus_set()
        lb.bind("<Double-Button-1>", insert)

        tk.Label(win, text=de.FORMULA_HELP, bg=T.SURFACE, fg=T.MUTE, font=T.font(9), wraplength=460,
                 justify="left").grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 4), **pad)
        preview = tk.Label(win, text="", bg=T.SURFACE, fg=T.MUTE, font=T.font(9), wraplength=460, justify="left")
        preview.grid(row=6, column=0, columnspan=2, sticky="w", **pad)

        def check(*_):
            text = formula_var.get().strip()
            if not text:
                preview.configure(text="Preview: write a formula.", fg=T.MUTE)
                return False
            try:
                vals, empty = ds.preview_formula(text, col)
            except de.EditError as e:
                preview.configure(text=str(e), fg=T.BAD)
                return False
            first = ", ".join(_cell_text(v) for v in vals[:5])
            note = f"   ·   {empty} empty (a missing input, or e.g. log of 0)" if empty else ""
            preview.configure(text=f"Preview (first rows as shown): {first}{note}", fg=T.WARN_TEXT if empty else T.OK)
            return True
        formula_var.trace_add("write", check)
        check()

        def ok():
            if not name_var.get().strip():
                preview.configure(text="Give the column a name.", fg=T.BAD)
                return
            if check():
                out["v"] = ("save", name_var.get().strip(), formula_var.get().strip())
                win.destroy()

        def remove():
            out["v"] = ("remove", ds.columns[col], ds.computed_formula(col))
            win.destroy()

        btns = tk.Frame(win, bg=T.SURFACE)
        btns.grid(row=7, column=0, columnspan=2, sticky="ew", padx=14, pady=(10, 12))
        if editing:
            T.FlatButton(btns, text="Remove column", kind="danger", command=remove).pack(side="left")
        T.FlatButton(btns, text="Save" if editing else "Add column", kind="primary", command=ok).pack(side="right")
        T.FlatButton(btns, text="Cancel", kind="secondary", command=win.destroy).pack(side="right", padx=(0, 6))
        win.bind("<Return>", lambda e: ok())
        win.bind("<Escape>", lambda e: win.destroy())
        win.grab_set()
        formula_entry.focus_set() if editing else win.after_idle(lambda: win.focus_force())
        self._ed_dialog = win
        self._ed_dialog_vars = dict(name=name_var, formula=formula_var, preview=preview, ok=ok, remove=remove)
        self.root.wait_window(win)
        return out.get("v")

    def editor_set_wavelengths(self, wavelengths):
        """Load Wavelength on the Load data page: one value per loaded spectral column."""
        ds = getattr(self, "data_editor", None)
        wl = np.asarray(wavelengths, dtype=float).ravel()
        if ds is None or len(wl) != len(ds.spec_cols):
            return
        ds.wavelengths = wl
        if str(getattr(self, "data_status", "RAW")).startswith("RAW"):
            self.wavelengths = wl[ds.active()["spec_index"]]

    # ------------------------------------------------------------------ for the Build model page
    def editor_sample_set_names(self):
        ds = getattr(self, "data_editor", None)
        return list(ds.sample_sets) if ds is not None else []

    def editor_variable_set_names(self):
        ds = getattr(self, "data_editor", None)
        return list(ds.variable_sets) if ds is not None else []

    def editor_variable_set_in_use(self):
        ds = getattr(self, "data_editor", None)
        return ds.variable_set_in_use if ds is not None else None

    def editor_use_variable_set(self, name):
        """Model on one variable set (None: all included variables). Rebuilds the working data. True if done."""
        ds = getattr(self, "data_editor", None)
        if ds is None or name == ds.variable_set_in_use:
            return ds is not None
        before = ds.revision
        self._editor_change(ds.use_variable_set, name)
        return ds.revision != before

    def editor_test_mask(self, name, n_rows):
        """Boolean mask over the rows of input_data for a sample set, or raises EditError."""
        ds = getattr(self, "data_editor", None)
        keys = getattr(self, "editor_row_keys", None)
        if ds is None or keys is None:
            raise de.EditError("Sample sets come from the Data editor: load data first.")
        if len(keys) != n_rows:
            raise de.EditError("The working data no longer has the rows the Data editor gave it (were rows removed "
                               "elsewhere?). Make any change in the Data editor, or reload the data.")
        return ds.set_mask(name, keys)
