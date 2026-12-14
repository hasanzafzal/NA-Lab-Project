# Fuel Route desktop app

Launch from your graphical desktop terminal:

```bash
./gui/run_gui.sh
```

Or use `.venv/bin/python gui/app.py`. The launcher finds the project venv even when started from another folder.

## Everyday use

1. Choose the Opel refill comparison or the VED trip on **Start**, or select either example under **Real data**.
2. Click **Calculate real examples**. This calculates both real cases and their graphs.
3. Read the **Answer** cards and their plain-language explanation.
4. Open **Graphs** to view the journey, comparison bars or the first five shaded trapezoids. Fit, zoom, scroll and save images without leaving the app.
5. Open **Data & tables** to inspect supplied inputs and calculated outputs. Next/Previous browses all rows; Save CSV copy exports the original complete file without changing precision.
6. Open **How it is calculated** for an explanation using actual recorded values.


## Occasional tools

The **Tools** tab contains software checks, the complete demonstration, downloads/importing, custom comparison-folder selection, Jupyter and the activity log. The main calculation screens stay focused on the data and answer.

- **Check the project:** run tests, or run the complete demonstration including both real examples and their graphs. Notebook execution is an optional checkbox, off by default.
- **Manage data:** the bundled inputs are ready to use. Download the original public files or choose an existing source ZIP, then rebuild public inputs if needed. Downloads can be large. Choose a custom folder containing matching `trip_log.csv` and `refuel.csv` to run another comparison. The app hides results and graphs belonging to a different folder until you calculate.
- **Notebook:** open the original notebook in your browser or execute it and save a separate copy under `outputs/notebooks/`. The notebook documents the bundled public examples and does not analyse custom comparison folders.
- **Activity log:** detailed progress and explicit errors, available when needed. Calculations run in background processes, so you can continue exploring tabs.
- **Source records:** browse the original published refill history and the interval-selection audit inside the app.

The Stop button cancels a running job. Interrupted jobs may leave partial outputs, so run the calculation again before treating outputs as refreshed. Closing the GUI also stops its job and Jupyter server.

The app uses the existing numerical functions and the launching interpreter. Start it with the project venv. No calculation or dataset values are changed by the interface. Tkinter is required; it is already available in the current environment. Pillow, used for smooth graph sizing, is included in requirements.

For verification without a desktop:

```bash
.venv/bin/python gui/workflow.py real
.venv/bin/python gui/workflow.py all --skip-notebook
```

Desktop rendering and Jupyter launching need local socket access, which the assistant's sandbox blocks. The background calculations, generated graphs, CSV pagination and result-loading logic can be checked there.

## Manual test: add your own readings

Open **Manual test** next to Real data. Choose Opel or VED, then **Load original readings**. For Opel, the app uses the matching CSV folder currently selected under Manage data.

Enter seconds after the current final reading, speed in km/h, and fuel rate in L/h. **Add reading + recalculate** appends a new point to an in-memory copy and immediately shows original fuel, additional fuel and combined fuel. Elapsed seconds and hours, interval widths and individual fuel contributions are visible in the tables. The first added point forms a trapezoid with the last recorded point.

For example, use **Paste several readings…** and enter:

```text
60,30,2
60,20,1
```

This adds a point 60 seconds after the old endpoint, followed by another point 60 seconds later. With the bundled data and the default continuation of the last session, the combined estimates are approximately **35.556563 L for Opel** or **0.708392 L for VED**. Two added rows give 34,040 total Opel readings or 473 VED readings.

Use **Start a new logging session** when the gap should be excluded. The first point in a new session contributes no fuel until a second point is added in that session. The checkbox resets after each individual addition. Pasted rows all continue the current final session.

Undo the last reading, remove all manual readings, or save the full combined CSV with each row labelled Recorded or Manual test. Each example retains its own draft during the app session. Drafts disappear on exit unless exported. Original inputs and verified Real data outputs are not overwritten, and exports to protected input/result locations are rejected.

The original Opel refill covers the original recorded period. An extended manual journey needs a new matching refill before making a valid purchased-fuel comparison. This tab demonstrates how extra readings affect integration; it does not turn manual entries into recorded measurements.
