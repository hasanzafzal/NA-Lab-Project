# Fuel analysis desktop GUI

From the project root, run:

```bash
.venv/bin/python gui/app.py
```

On Linux you can also launch the executable `gui/run_gui.sh`. It finds the project and its venv even when launched from another working directory. Run it from your graphical desktop session. Tkinter is required; it is already available in the current project environment.

Choose **Run full workflow** for tests → analysis → all three graphs → notebook execution. The notebook option is checked initially; uncheck it to run the calculations and graphs without launching a Jupyter kernel. Normal runs use the included CSVs and do not download the large source dataset again.

- **Results:** saved totals and an explanation of the three independent cases.
- **Graphs:** embedded graph previews, with a button to open the full image.
- **CSV tables:** selectable tables, limited to the first 300 rows to keep the window responsive; open a CSV to inspect all rows.
- **Activity log:** live output and explicit success/failure status.
- **Stop current job:** terminates the running job; interrupted jobs can leave partial outputs. Closing the GUI also stops its jobs and Jupyter server.

Individual controls run the analysis, graphs, tests or notebook. **Execute notebook** runs all cells without opening a browser and saves a separate executed copy under `outputs/notebooks/`; the original notebook is preserved. **Open Jupyter notebook** launches the existing notebook in your browser. Server details are in the ignored local `outputs/jupyter.log`. The server is stopped when you close this GUI.

The optional source controls download the original public dataset, inspect an existing ZIP, and rebuild the converted CSVs. Inspection and conversion are separate steps. Rebuild uses the importer's existing protection against overwriting unrelated collected data. Downloads can be large and require internet access.

You can select another directory containing matching `trip_log.csv` and `refuel.csv` for analysis and graphs. Results are written to the existing output folder. The notebook documents the bundled public data, so uncheck notebook execution when using custom CSVs. Rebuilding public CSVs always targets the project's bundled `data/collected/` folder.

The GUI uses the same interpreter that launches it, so launching with `.venv/bin/python` also runs jobs and notebook kernels in that venv. All computations use the existing analysis functions; the desktop layer does not change the numerical method or source values.

For troubleshooting without opening a window:

```bash
.venv/bin/python gui/workflow.py all --skip-notebook
```

Desktop display and Jupyter kernel launching require local socket access. These cannot be exercised inside the assistant's restricted sandbox; the calculation/plot worker can run there.
