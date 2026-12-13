# Public Opel Corsa source

Downloaded, inventoried and converted. Source: Pedro Cuisinier / pedro2025, [OBD2_panel_opel_2012](https://www.kaggle.com/datasets/pedro2025/obd2-panel-opel-2012). Logger and model definitions: https://github.com/pedro2025-prog/obd2-live-panel. Attribute the source and consult its dataset terms when redistributing.

`inventory.json` records the archive checksum, file schemas and row counts. The original million-row telemetry, CAN logs and archive stay ignored by Git. `refueling_history.csv` preserves the small original published table; `interval_audit.csv` records checks and exclusions for every telemetry tank. Normal analysis uses the included converted CSVs and needs no raw download.

```bash
python3 download_public_dataset.py
python3 import_opel_data.py
```

The downloader can also inspect an existing download with `--archive /path/to/download.zip`. The importer streams the telemetry, selects the earliest eligible interval, then converts its readings without adjusting values to match fuel purchases. Eligibility requires finite nonnegative base/corrected rates and speeds, chronological sessions, at least two points per session, maximum within-session gap 5 seconds, matching refill dates, source distance agreement within 1%, and corrected integral reconciliation within 0.01 L of published `Trapez_l`. These are mapping/consistency checks, not proof of complete physical coverage.

The source `reverse_engineering.md` explicitly maps telemetry tank 25 to refill ID 27. The +2 relation is additionally checked against dates, distance and source integral for candidates. Selected telemetry tank 9 maps to refill ID 11, spanning published refill dates 2025-09-22 to 2025-11-04. No interval is selected by proximity to purchased litres.

`REAL_FUEL_USAGE_ML_MIN` is the MAF-derived rate corrected with STFT/LTFT (source documentation, final data-field definitions), not an independent fuel meter. Multiply by 0.06 for L/h. Cumulative fuel counters and `Trapez_l` are derived integration outputs and are not ground truth. Only published `Refueling` (36.22 L for the selected record) is used for the pump comparison. No recalibration is fitted here.

Between-session gaps remain unobserved; no interpolation or assumption of engine-off is made. `Total_km` is labelled source-reported distance because its independent odometer origin is not established. Absolute odometers and receipt numbers are not fabricated. Owner-reported pump values are available, but receipt images and independently verified continuous coverage are not. The case spans multiple journeys and is not a confirmed delivery route. Full conversion provenance and hashes are in `../../collected/provenance.json`.
