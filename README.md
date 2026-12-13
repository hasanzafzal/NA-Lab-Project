# NA Lab Project

Estimation of Fuel Consumption on a Delivery Route Using the Composite Trapezoidal Rule

Numerical Analysis Lab, Fall 2026, Bahria University, Islamabad.

**Group:** Hasan Zahid, Hashir bin Asad, Hassan Ali

## What it does

The notebook integrates the recorded fuel rate (L/hr) over time to estimate the fuel used on one trip from the Vehicle Energy Dataset (VED): vehicle 119, trip 1025, 471 readings over about 5.2 minutes. The readings are unevenly spaced, so the trapezoidal rule is applied interval by interval.

## Results

| Quantity | Value |
|---|---|
| Primary estimate, all 471 readings | 0.565476 L |
| Stride-5 sensitivity estimate | 0.584297 L |
| Stride-5 difference from full-resolution estimate | 3.3283 % |
| Distance | 3.206 km |

The primary estimate uses all recorded readings. The stride-5 comparison measures sampling sensitivity; it is not error against purchased fuel. A measured full-to-full comparison remains pending until the two files in `data/collected/` contain matching route and refill data. The error does not fall steadily as more readings are used; section 9 of the notebook explains why.

## Simulated numerical validation

The real VED result is supplemented by a separate **SIMULATED** delivery cycle, generated from declared speed/fuel formulas. Its analytically known fuel total is **0.992 L**; 5-second trapezoidal sampling gives **0.991783908 L**, an error of **0.0217835%**. This validates numerical integration under the model assumptions, not real fuel purchasing. No receipt or purchased-fuel value is fabricated. See `data/simulated/README.md`.

## Folder layout

| Path | Contents |
|---|---|
| `notebooks/Fuel_Consumption_Analysis.ipynb` | Analysis and discussion |
| `data/original/VED_DynamicData/` | Weekly VED measurement files |
| `data/original/VED_Static_Data_ICE&HEV.xlsx` | Vehicle details |
| `data/collected/` | Measured route/refill templates, currently pending |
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

This runs both the existing VED analysis and the separate simulated validation. The measured comparison stays pending while the collected CSVs are empty. To display the simulated-route graph after installing the project requirements:

```bash
python3 plot_simulation.py
```

Input validation and numerical checks:

```bash
python3 -m unittest discover -s tests -v
```

The command-line runner and notebook share `fuel_analysis.py`. Invalid data stops the comparison; empty collected files are reported as pending. Physical fill-to-fill coverage must still be checked during data collection.
