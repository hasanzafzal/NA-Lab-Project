# NA Lab Project

Estimation of Fuel Consumption on a Delivery Route Using the Composite Trapezoidal Rule

Numerical Analysis Lab, Fall 2026, Bahria University, Islamabad.

**Group:** Hasan Zahid, Hashir bin Asad, Hassan Ali

For a plain-language explanation of the problem, real datasets, trapezoid calculations, CSV files and separate simulation, read [Project explained simply](PROJECT_EXPLAINED_SIMPLY.md).

## What it does

The notebook integrates the recorded fuel rate (L/hr) over time to estimate the fuel used on one trip from the Vehicle Energy Dataset (VED): vehicle 119, trip 1025, 471 readings over about 5.2 minutes. The readings are unevenly spaced, so the trapezoidal rule is applied interval by interval.

## Results

| Quantity | Value |
|---|---|
| Primary estimate, all 471 readings | 0.565476 L |
| Stride-5 sensitivity estimate | 0.584297 L |
| Stride-5 difference from full-resolution estimate | 3.3283 % |
| Distance | 3.206 km |

The primary estimate uses all recorded readings. The stride-5 comparison measures sampling sensitivity; it is not error against purchased fuel. A separate published Opel Corsa dataset now supplies matching telemetry and owner-reported pump-refill records; see below. The error does not fall steadily as more readings are used; section 9 of the notebook explains why.

## Simulated numerical validation

The real VED result is supplemented by a separate **SIMULATED** delivery cycle, generated from declared speed/fuel formulas. Its analytically known fuel total is **0.992 L**; 5-second trapezoidal sampling gives **0.991783908 L**, an error of **0.0217835%**. This validates numerical integration under the model assumptions, not real fuel purchasing. No receipt or purchased-fuel value is fabricated. See `data/simulated/README.md`.

## Folder layout

| Path | Contents |
|---|---|
| `notebooks/Fuel_Consumption_Analysis.ipynb` | Analysis and discussion |
| `data/original/VED_DynamicData/` | Weekly VED measurement files |
| `data/original/VED_Static_Data_ICE&HEV.xlsx` | Vehicle details |
| `data/collected/` | Converted public Opel telemetry, matching refill and provenance |
| `data/simulated/` | Explicitly simulated cycle and analytical model metadata |
| `outputs/graphs/` | Drive-cycle graph |
| `outputs/results/` | Result tables (CSV) |

## How to run

From the project folder:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
jupyter notebook notebooks/Fuel_Consumption_Analysis.ipynb
```

On macOS or Linux, activate with `source .venv/bin/activate`. Then choose **Run All**. The notebook can run from the root or `notebooks` folder and rewrites the files in `outputs/`.

For integration and CSV results without installing notebook dependencies:

```bash
python3 fuel_analysis.py
```

This runs the VED analysis, the published Opel pump-refill comparison and the separate simulated validation. The converted Opel CSVs are included, so normal runs need no download. To display the simulated-route graph after installing the project requirements:

```bash
python3 plot_simulation.py
```

Input validation and numerical checks:

```bash
python3 -m unittest discover -s tests -v
```

The command-line runner and notebook share `fuel_analysis.py`. Invalid data stops the comparison; empty collected files are reported as pending. Published logging gaps are excluded without assuming the engine was off; continuous physical coverage is not independently verified.

## Published pump-refill comparison

Source: [Pedro Cuisinier / pedro2025, Opel Corsa OBD2 dataset](https://www.kaggle.com/datasets/pedro2025/obd2-panel-opel-2012). This is a separate real car example across multiple journeys, not the VED trip or a confirmed delivery run.

| Quantity | Value |
|---|---|
| Period between published refills | 22 September–4 November 2025 |
| Readings / logging sessions | 34,038 / 24 |
| Composite-trapezoidal fuel estimate | 35.510696 L |
| Owner-reported pump refill | 36.220000 L |
| Estimate minus refill | −0.709304 L |
| Absolute difference / pump litres | 1.958321% |

The primary rate is the source's STFT/LTFT-corrected MAF estimate, converted from ml/min to L/h by multiplying by 0.06. Despite the source column's `REAL_` prefix, it is model-derived, not a direct fuel-flow measurement. The uncorrected MAF baseline gives 32.740455 L (9.606696% difference). Rates and pump litres are not tuned to agree.

The importer selects the earliest interval passing its declared quality and mapping checks, not the interval closest to the pump result. Telemetry tank 9 maps to refill ID 11. Published `Trapez_l` is used only to reconcile the mapping; independent comparison uses `Refueling`. Source-reported distance is a consistency check, not a verified odometer measurement. Receipt images are not supplied and complete driving/idling coverage cannot be established. Consequently 1.958321% is an observed discrepancy, not pure numerical error.

Plot after installing requirements:

```bash
python3 plot_actual_comparison.py
```

Optional regeneration from the original download:

```bash
python3 download_public_dataset.py
python3 import_opel_data.py
```

Source references, hashes, mapping and field definitions are in `data/collected/provenance.json`; all candidate intervals and exclusion reasons are in `data/external/opel_corsa/interval_audit.csv`. The large original archive and raw CSVs are ignored by Git.

## Desktop GUI

Run the whole workflow from a single window:

```bash
.venv/bin/python gui/app.py
```

On Linux, `gui/run_gui.sh` also launches the application using the project venv. Choose **Real data → Calculate real examples**, then explore Answer, Graphs, Data & tables, and How it is calculated. Simulation has its own separate tab and run button. Tools contains checks, downloads, importing and optional notebook execution. Graphs can be zoomed and CSVs paged inside the app. See [GUI instructions](gui/README.md).
