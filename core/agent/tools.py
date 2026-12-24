"""Tool definitions. Inputs are pydantic models: a wrong type or an out-of-range value (a text window size, 0 PLS
components) is rejected and sent back to the language model before any calculation runs. Steps that change the
project or write files carry needs_approval=True and wait for a person."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, ValidationError, field_validator


class NoArgs(BaseModel):
    pass


class DatasetArg(BaseModel):
    dataset: str = Field(description="Dataset name, for example D1.")


class SetRoles(BaseModel):
    dataset: str
    reference_columns: List[str] = Field(min_length=1, description="Columns holding the reference (lab) values to model.")
    sample_id_column: Optional[str] = Field(None, description="Column naming the physical sample; replicate scans share it.")


class Exclude(BaseModel):
    dataset: str
    spectra: List[str] = Field(min_length=1, max_length=200, description="Spectrum names to leave out.")
    reason: str = Field(min_length=5, description="Why, in words a reviewer will read in the audit trail.")


class Step(BaseModel):
    op: Literal["snv", "msc", "savgol", "deriv1", "deriv2", "row_center", "unit_vector", "area_norm", "max_norm"]
    window: Optional[int] = Field(None, ge=5, le=51, description="Savitzky-Golay window (odd).")
    poly: Optional[int] = Field(None, ge=1, le=4, description="Savitzky-Golay polynomial order.")

    @field_validator("window")
    @classmethod
    def odd(cls, v):
        if v is not None and v % 2 == 0:
            raise ValueError("the Savitzky-Golay window must be odd")
        return v

    def model_post_init(self, _):
        if self.op == "savgol" and (self.window is None or self.poly is None):
            raise ValueError("savgol needs window and poly")
        if self.poly is not None and self.window is not None and self.poly >= self.window:
            raise ValueError("poly must be smaller than window")


class BuildPLS(BaseModel):
    dataset: str
    preprocessing: List[Step] = Field(default_factory=list, max_length=6,
                                      description="Applied in order, e.g. [{op: snv}, {op: savgol, window: 11, poly: 2}, {op: deriv1}].")
    wavelength_min: Optional[float] = None
    wavelength_max: Optional[float] = None
    max_components: int = Field(15, ge=1, le=30)
    split: Literal["kennard_stone", "random"] = "kennard_stone"
    test_fraction: float = Field(0.25, ge=0.1, le=0.4)


class SaveModel(BaseModel):
    model_id: str = Field(pattern=r"^M\d+$")
    file_name: str = Field(min_length=1, max_length=80)


class ModelArg(BaseModel):
    model_id: str = Field(pattern=r"^M\d+$")


class Predict(BaseModel):
    model: str = Field(description="A built model ID (M1 …) or a saved .sfmodel file name.")
    dataset: str


# name: (input model, workspace method, needs approval, description, plain-language summary for the approval card)
TOOLS = {
    "list_datasets": (NoArgs, lambda ws: {"datasets": [ws.describe(n) for n in ws.datasets]}, False,
                      "Summaries of all datasets added by the user: size, wavelength range, columns with statistics, roles.",
                      lambda a: "List the datasets"),
    "set_data_roles": (SetRoles, lambda ws, **a: ws.set_roles(**a), True,
                       "Declare which columns are reference values and which (optional) column identifies the sample.",
                       lambda a: f"Use {', '.join(a['reference_columns'])} as reference values in {a['dataset']}"
                                 + (f", samples identified by {a['sample_id_column']}" if a.get("sample_id_column") else "")),
    "exclude_spectra": (Exclude, lambda ws, dataset, spectra, reason: ws.exclude(dataset, spectra, reason), True,
                        "Leave named spectra out of model building, with a reason recorded in the audit trail.",
                        lambda a: f"Exclude {len(a['spectra'])} spectra from {a['dataset']}: {a['reason']}"),
    "build_pls_model": (BuildPLS, lambda ws, **a: ws.build_pls(**{**a, "preprocessing": a["preprocessing"]}), False,
                        "Build a PLS regression model with the given preprocessing; components chosen by sample-grouped "
                        "5-fold CV; independent test set split by sample. Returns statistics only. Nothing is saved.",
                        lambda a: "Build a PLS model"),
    "compare_models": (NoArgs, lambda ws: ws.compare(), False, "Table of all models built so far.",
                       lambda a: "Compare models"),
    "save_model": (SaveModel, lambda ws, **a: ws.save_model(**a), True,
                   "Save a built model as a .sfmodel file in the output folder.",
                   lambda a: f"Save model {a['model_id']} as {a['file_name']}.sfmodel"),
    "write_model_report": (ModelArg, lambda ws, model_id: ws.model_report(model_id), True,
                           "Write the corporate PDF model report for a built model to the output folder.",
                           lambda a: f"Write the PDF report for model {a['model_id']}"),
    "predict": (Predict, lambda ws, **a: ws.predict(**a), True,
                "Predict a dataset with a model (with T²/Q out-of-model check) and write an Excel file.",
                lambda a: f"Predict {a['dataset']} with {a['model']} and write the results to Excel"),
}


def schemas():
    out = []
    for name, (Model, _, approval, desc, _) in TOOLS.items():
        sch = Model.model_json_schema()
        sch.pop("title", None)
        out.append({"name": name, "description": desc + (" Requires the user's approval." if approval else ""),
                    "parameters": sch})
    return out


def validate(name, args):
    """Returns (clean args dict, None) or (None, error message for the model)."""
    if name not in TOOLS:
        return None, f"Unknown tool {name}. Available: {', '.join(TOOLS)}."
    try:
        m = TOOLS[name][0].model_validate(args or {})
    except ValidationError as e:
        errs = "; ".join(f"{'.'.join(map(str, x['loc'])) or 'input'}: {x['msg']}" for x in e.errors())
        return None, f"Invalid arguments for {name}: {errs}. Correct them and call again."
    return m.model_dump(), None
