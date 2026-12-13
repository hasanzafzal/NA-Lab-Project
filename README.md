# NA Lab Project

Estimation of Fuel Consumption on a Delivery Route Using the Composite Trapezoidal Rule

Numerical Analysis Lab, Fall 2026, Bahria University, Islamabad.

**Group:** Hasan Zahid, Hashir bin Asad, Hassan Ali

## What it does

The notebook integrates the recorded fuel rate (L/hr) over time to estimate the fuel used on one trip from the Vehicle Energy Dataset (VED): vehicle 119, trip 1025, 471 readings over about 5.2 minutes. The readings are unevenly spaced, so the trapezoidal rule is applied interval by interval.

## Results

| Quantity | Value |
|---|---|
| Full-resolution reference | 0.5655 L |
| Estimate using every 5th reading | 0.5843 L |
| Relative error | 3.33 % |
| Distance | 3.206 km |

The reference is the integral of all recorded readings, not a measured refuelling amount. The error does not fall steadily as more readings are used; section 9 of the notebook explains why.

## Folder layout

| Path | Contents |
|---|---|
| `notebooks/Fuel_Consumption_Analysis.ipynb` | Analysis and discussion |
| `data/original/VED_DynamicData/` | Weekly VED measurement files |
| `data/original/VED_Static_Data_ICE&HEV.xlsx` | Vehicle details |
| `data/collected/` | Own route readings and refuelling receipt figure (see its README) |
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

On macOS or Linux, activate with `source .venv/bin/activate`. Then choose **Run All**. The notebook uses paths relative to the `notebooks` folder and rewrites the files in `outputs/`.
