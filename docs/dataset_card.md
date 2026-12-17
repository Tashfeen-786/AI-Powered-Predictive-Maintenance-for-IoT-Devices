# Dataset Card — AI4I 2020 Predictive Maintenance Dataset

**Used by:** AI-Powered Predictive Maintenance System for IoT Devices
**Author:** Mohammad Tashfeen

## Summary

Synthetic industrial dataset modeling the failure of turbofan engines, built to
benchmark data-driven predictive maintenance. One row per produced unit with
process measurements and five failure-mode labels.

## Provenance

| Field | Value |
|---|---|
| Name | AI4I 2020 Predictive Maintenance Dataset |
| Repository | UCI Machine Learning Repository (dataset ID 601) |
| Official URL | https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset |
| Download URL | https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip |
| Format | ZIP containing `ai4i2020.csv` |
| License | **CC BY 4.0** — attribution: *Sakar, C.O., et al. (2020). AI4I 2020 Predictive Maintenance Dataset. UCI Machine Learning Repository.* |
| Acquisition | Downloaded by `scripts/download_dataset.py`; SHA-256 verified; 10,000 rows asserted by tests |
| Local copies | `data/raw/ai4i2020.csv` (original), `data/processed/ai4i2020_clean.csv` (cleaned) |

## Schema

| Column | Type | Unit | Description |
|---|---|---|---|
| `UDI` | int | — | unique device identifier (not used as a feature) |
| `Product ID` | str | — | quality variant L/M/H (identifier, not used as feature) |
| `Type` | str | — | L (6,000) / M (2,997) / H (1,003) — used, one-hot encoded |
| `Air temperature [K]` | float | K | process air temperature |
| `Process temperature [K]` | float | K | process temperature |
| `Rotational speed [rpm]` | float | rpm | spindle speed (derived from power draw) |
| `Torque [Nm]` | float | Nm | torque |
| `Tool wear [min]` | float | min | tool wear of the unit |
| `Machine failure` | int {0,1} | — | **target**: did the unit fail? |
| `TWF`, `HDF`, `PWF`, `OSF`, `RNF` | int {0,1} | — | failure-mode indicators (not prediction targets) |

## Statistics (verified at runtime, see `outputs/dataset_inspection.json`)

- Shape: **10,000 rows × 14 columns**
- Missing values: **0** · Duplicates: **0** · Label values: only {0,1}
- Failures: **339 (3.39 %)** → class imbalance **≈ 28.5 : 1**
- Failure modes: TWF 46 · HDF 115 · PWF 95 · OSF 98 · RNF 19
- Ranges: air 295.3–304.5 K · process 305.7–313.8 K · speed 1,168–2,886 rpm ·
  torque 3.8–76.6 Nm · wear 0–253 min
- Type split: L 6,000 / M 2,997 / H 1,003

## Intended use & evaluation context

- Binary classification of `Machine failure` from the 8 usable features.
- Evaluation: stratified 80/20 split (seed 42) + 5-fold stratified CV on train;
  test set touched once after model selection; metrics emphasise failure-class
  recall/F1/PR-AUC because of the imbalance.
- The repository asserts: rows/cols, no missing/duplicate values, valid labels,
  disjoint train/test (tests `test_dataset.py`, `test_features.py`).

## Limitations & ethical considerations

1. **Synthetic data** — generated from a simulation model of turbofan engines,
   not from a real factory; real-world transfer is unproven.
2. **Cross-sectional** — no timestamps, no failure lead-times, no sequences;
   time-series models (LSTM) cannot be trained honestly.
3. **No vibration / electrical-current / humidity columns** — those channels in
   this project come only from the virtual simulator and drive the threshold-alert
   layer, not the classifier.
4. **Identifier leakage risk** — `UDI`/`Product ID` are excluded as features.
5. Failure rates in production are typically far lower than 3.39 %; precision on
   real fleets would be much worse than the test set suggests.
6. Fairness/safety: predictions are decision support for a student demo — never
   used as a safety interlock.

## Attribution text for the project

> This project uses the AI4I 2020 Predictive Maintenance Dataset
> (CC BY 4.0), UCI Machine Learning Repository —
> Sakar, C.O., Polat, S., Katircioglu, M., Kastro, Y. (2020).
