# Fuel Route desktop app

Launch from your graphical desktop terminal:

```bash
./gui/run_gui.sh
```

Or use `.venv/bin/python gui/app.py`. The launcher finds the project venv even when started from another folder.

## Everyday use

1. Open **Real data** and choose the refill comparison or the short VED trip.
2. Click **Calculate real examples**. This calculates both real cases and their graphs; it does not run the simulation.
3. Read the **Answer** cards and their plain-language explanation.
4. Open **Graphs** to view the journey, comparison bars or the first five shaded trapezoids. Fit, zoom, scroll and save images without leaving the app.
5. Open **Data & tables** to inspect supplied inputs and calculated outputs. Next/Previous browses all rows; Save CSV copy exports the original complete file without changing precision.
6. Open **How it is calculated** for an explanation using actual recorded values.

**Simulation** is a separate main tab with its own Run simulation button, answers, graphs and tables. It uses generated data and an exact mathematical reference, not purchased fuel.

## Occasional tools

The **Tools** tab contains software checks, the complete demonstration, downloads/importing, custom comparison-folder selection, Jupyter and the activity log. The main calculation screens stay focused on the data and answer.

- **Check the project:** run tests, or run the complete demonstration including both real examples and the separate simulation. Notebook execution is an optional checkbox, off by default.
- **Manage data:** the bundled inputs are ready to use. Download the original public files or choose an existing source ZIP, then rebuild public inputs if needed. Downloads can be large. Choose a custom folder containing matching `trip_log.csv` and `refuel.csv` to run another comparison. The app hides results and graphs belonging to a different folder until you calculate.
- **Notebook:** open the original notebook in your browser or execute it and save a separate copy under `outputs/notebooks/`. The notebook documents the bundled public examples and does not analyse custom comparison folders.
- **Activity log:** detailed progress and explicit errors, available when needed. Calculations run in background processes, so you can continue exploring tabs.
- **Source records:** browse the original published refill history and the interval-selection audit inside the app.

The Stop button cancels a running job. Interrupted jobs may leave partial outputs, so run the calculation again before treating outputs as refreshed. Closing the GUI also stops its job and Jupyter server.

The app uses the existing numerical functions and the launching interpreter. Start it with the project venv. No calculation or dataset values are changed by the interface. Tkinter is required; it is already available in the current environment. Pillow, used for smooth graph sizing, is included in requirements.

For verification without a desktop:

```bash
.venv/bin/python gui/workflow.py real
.venv/bin/python gui/workflow.py simulation
.venv/bin/python gui/workflow.py all --skip-notebook
```

Desktop rendering and Jupyter launching need local socket access, which the assistant's sandbox blocks. The background calculations, generated graphs, CSV pagination and result-loading logic can be checked there.
