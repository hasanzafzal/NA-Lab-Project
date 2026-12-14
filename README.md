# NA Lab Project

Estimation of Fuel Consumption on a Delivery Route Using the Composite Trapezoidal Rule

Numerical Analysis Lab, Fall 2026, Bahria University, Islamabad.

**Group:** Hasan Zahid, Hashir bin Asad, Hassan Ali

For a plain-language explanation of the problem, real datasets, trapezoid calculations and CSV files, read [Project explained simply](PROJECT_EXPLAINED_SIMPLY.md).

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

## Folder layout

| Path | Contents |
|---|---|
| `notebooks/Fuel_Consumption_Analysis.ipynb` | Analysis and discussion |
| `data/original/VED_DynamicData/` | Weekly VED measurement files |
| `data/original/VED_Static_Data_ICE&HEV.xlsx` | Vehicle details |
| `data/collected/` | Converted public Opel telemetry, matching refill and provenance |
| `outputs/graphs/` | Drive-cycle graph |
| `outputs/results/` | Result tables (CSV) |

## Clone, set up and run

This is a Python project. **No separate compilation step or C/C++ compiler is needed.** Run the Python files using the project virtual environment.

### Requirements

- Git.
- Python **3.10 or newer** (the project has been checked with Python 3.13).
- A graphical desktop and Tkinter for the GUI.
- Internet access for cloning and installing packages. The included datasets need no extra download for normal use.

If the repository is private, your GitHub account must have access. Everyone creates their own `.venv`; virtual environments are not included in Git.

### 1. Clone the repository

```bash
git clone https://github.com/hasanzafzal/NA-Lab-Project.git
cd NA-Lab-Project
```

Run all following commands from this project folder.

### 2. Create and activate a virtual environment

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell:**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can use the venv directly without changing your execution policy:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe gui/app.py
```

Those two commands install the requirements and launch the app; activation is optional when you use the explicit interpreter path.

### 3. Install dependencies

With the venv activated, use this on either platform:

```bash
python -m pip install -r requirements.txt
```

You normally do this once. Install again if `requirements.txt` changes after updating the project.

### 4. Launch the desktop app

```bash
python gui/app.py
```

On Linux, you can alternatively launch with the executable script, which automatically uses the project venv:

```bash
./gui/run_gui.sh
```

Use the app in this order:

1. On **Start**, choose **Opel** or **VED**, or open **Real data** and select an example.
2. Click **Calculate real examples**. Both examples run separately.
3. Inspect **Answer**, **Graphs**, **Data & tables**, and **How it is calculated**.
4. For your own extra readings, open **Manual test**, choose an example, load its original readings, then add one reading or paste several. These what-if calculations keep the real datasets and verified results unchanged.
5. Open **Tools → Check the project** to run software checks or the complete demonstration. Detailed progress and errors appear in **Tools → Activity log**.

Expected results with the bundled data:

| Case | Expected result |
|---|---|
| VED | Approximately **0.565476 L** over **3.206 km** |
| Opel | Approximately **35.510696 L** versus **36.22 L** published refill; **1.958321%** difference |

The app displays rounded numbers. Tables and exported files retain more detail. See [GUI instructions](gui/README.md) for manual-entry examples and individual controls.

### 5. Run checks or calculations without the GUI

With the venv activated:

```bash
python -m unittest discover -s tests -v
python fuel_analysis.py
```

The tests should finish with **OK**. The second command calculates the VED and Opel results and writes tables under `outputs/results/`.

To calculate results and generate all real-data graphs without opening a desktop window:

```bash
python gui/workflow.py all --skip-notebook
```

This runs tests, calculations and graph generation. Output graphs are saved under `outputs/graphs/`.

### 6. Open the optional Jupyter notebook

```bash
jupyter notebook notebooks/Fuel_Consumption_Analysis.ipynb
```

In Jupyter, choose **Restart Kernel and Run All Cells**, or its equivalent. You can also open or execute the notebook from the app's **Tools → Notebook** tab. The notebook works from the project root or `notebooks` folder.

### Next time you run the project

You do not need to clone it, recreate the venv or reinstall unchanged requirements each time.

**Linux / macOS:**

```bash
cd NA-Lab-Project
source .venv/bin/activate
python gui/app.py
```

**Windows PowerShell:**

```powershell
cd NA-Lab-Project
.\.venv\Scripts\python.exe gui/app.py
```

Use the actual path to your cloned folder if your terminal starts elsewhere. Close the desktop window when finished; use `deactivate` to leave an activated venv.

### Dataset availability and troubleshooting

- **Do I need to download the data again?** No. The repository includes the VED files, converted Opel inputs and source metadata. The large original Opel ZIP and raw logs are excluded from Git. Fetch those only if you want to inspect the original download or rebuild the conversion; use **Tools → Manage data** or the optional commands below.
- **`python: command not found` on Linux:** create the venv with `python3`, then activate it. Alternatively, use `.venv/bin/python gui/app.py` directly.
- **`ModuleNotFoundError`:** install requirements with the same venv interpreter used to launch the app. Use `python -m pip install -r requirements.txt` after activation.
- **`No module named tkinter`:** install your operating system's Tkinter package for your Python version, then relaunch the app. Tkinter is an OS/Python component, not installed by this requirements file.
- **Creating the venv fails:** install your operating system's Python venv support, then repeat step 2.
- **Cannot connect to a display:** launch the GUI from a graphical desktop session. The command-line workflow can run without a display.
- **Converted CSV changed after import:** provenance checks prevent using altered public inputs with stale metadata. Rebuild from the source or use a separate custom-data folder as described in [GUI instructions](gui/README.md).

The command-line runner, GUI and notebook share the validated integration code. Invalid data stops the comparison; empty comparison inputs are reported as pending. Continuous physical logging coverage is not independently verified.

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
python plot_actual_comparison.py
```

Optional regeneration from the original download:

```bash
python download_public_dataset.py
python import_opel_data.py
```

Source references, hashes, mapping and field definitions are in `data/collected/provenance.json`; all candidate intervals and exclusion reasons are in `data/external/opel_corsa/interval_audit.csv`. The large original archive and raw CSVs are ignored by Git.

## Desktop GUI

Run the whole workflow from a single window:

```bash
.venv/bin/python gui/app.py
```

On Linux, `gui/run_gui.sh` also launches the application using the project venv. Choose **Real data → Calculate real examples**, then explore Answer, Graphs, Data & tables, and How it is calculated. Tools contains checks, downloads, importing and optional notebook execution. Graphs can be zoomed and CSVs paged inside the app. See [GUI instructions](gui/README.md).

The **Manual test** tab lets you append one or several user-entered readings to an in-memory copy of Opel or VED. It recalculates the combined fuel and distance, displays the added trapezoid contributions, and can export a labelled test CSV. Original datasets and real-data outputs remain separate.
