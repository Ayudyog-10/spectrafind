"""Calculation core of SpectraFind: no Tk, so every function here can be unit-tested.

processing   - preprocessing steps, and the recipe that replays them on new spectra
validation   - sample grouping, calibration/test splits, grouped CV, validation statistics
diagnostics  - Hotelling T² and Q residual limits for out-of-model detection
model_store  - data-only model files (.sfmodel)
models       - custom estimators (SIMCA)
"""
