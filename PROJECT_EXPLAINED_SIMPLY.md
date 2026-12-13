# Our fuel project, explained simply

Read this in order. We explain the real data first. The simulated example comes last and stays separate.

**1. What is our assigned problem?**

Our project is number **36** in the supplied project PDF:

> Fuel used on a delivery route. Composite trapezoid on speed–time data. Integrate instantaneous fuel consumption over a drive cycle and compare with the fuel actually purchased.

In everyday words:

> A vehicle travels and uses fuel. Can we use its recorded readings to estimate how many litres it used? Can we compare that estimate with matching fuel-refill information?

A “drive cycle” means the changing pattern of driving, stopping and idling during a journey.

Our implementation uses two real vehicle examples. The VED example is one short trip. The Opel example spans several journeys between published refills. Neither is independently established as a delivery route. The simulated example at the end represents a delivery-style cycle.

**2. What information does a computer need?**

It needs a diary of vehicle readings. A CSV is simply a table saved as a text file: one row per reading and one column per type of information.

For our calculations, the important information is:

| Information | Simple meaning |
|---|---|
| Timestamp | When was the reading recorded? |
| Speed, km/h | How fast was the vehicle moving? |
| Fuel rate, L/h | How quickly was fuel being consumed at that moment? |

**Fuel rate and fuel used are different things.**

“7.8 litres per hour” is a rate. If that rate continued for one whole hour, the vehicle would use 7.8 litres. If it continued for only half a second, it would use a tiny fraction of that amount.

Our program calculates those tiny amounts between readings and adds them.

| Calculation | Result |
|---|---|
| Fuel rate multiplied by elapsed time | Fuel used in that interval |
| Speed multiplied by elapsed time | Distance travelled in that interval |

Fuel rate changes over time, so we need a method for estimating the amount between two different readings. That method is the trapezoidal rule.

**3. Exactly where are the trapezoids?**

Imagine a graph with time along the bottom and fuel rate going up the side.

Take two neighbouring recorded points. Draw a straight line between them. The shape under that line, down to the time axis, is a trapezoid. Its area represents fuel used during that short time interval.

The calculation is:

```text
Average fuel rate = (first fuel rate + next fuel rate) / 2
Elapsed hours     = (next timestamp - first timestamp) / 3600
Fuel used         = average fuel rate × elapsed hours
```

The division by 3600 applies when timestamps are in seconds. If timestamps are already in hours, no further conversion is needed.

Then the program repeats:

```text
Reading 1 → Reading 2: estimate a small amount of fuel
Reading 2 → Reading 3: estimate another small amount
Reading 3 → Reading 4: estimate another small amount
...
Add all these amounts → estimated total litres
```

“Composite” just means using many trapezoids and adding their areas.

The trapezoids operate on the **fuel-rate–time readings** to calculate fuel. The same method operates on **speed–time readings** to calculate distance. Speed alone does not tell us how many litres were consumed.

The Python function that adds the trapezoids is `composite_trapezoidal()` in [fuel_analysis.py](fuel_analysis.py).

**4. Do we enter limits, strips or step size?**

For these real-data calculations, the readings already supply the time range and sampling points.

- The first and last readings give the recorded time limits for a session.
- The difference between neighbouring timestamps gives each interval width.
- Different intervals can have different widths.
- We use all valid selected readings for the main estimate.

We do not invent equally spaced points or type a strip count for these recorded journeys.

One uninterrupted session with 471 readings has 470 intervals, so it gives 470 trapezoids.

---

**5. REAL DATA A: What is the VED dataset?**

VED stands for **Vehicle Energy Dataset**. The repository contains 54 weekly CSV files with recorded vehicle observations.

We do not add together every vehicle and every week. Our program selects this specific example:

| Item | What we use |
|---|---|
| File | `data/original/VED_DynamicData/VED_180808_week.csv` |
| Vehicle ID | 119 |
| Trip ID | 1025 |
| Readings in the selected trip | 471 |
| Recorded duration | 311.9 seconds, about 5.20 minutes |
| Required missing fuel-rate readings | 0 |

The original dataset has many columns. Our calculation uses these:

| Original column | How we use it |
|---|---|
| `VehId` | Select vehicle 119 |
| `Trip` | Select trip 1025 |
| `Timestamp(ms)` | Work out elapsed time |
| `Vehicle Speed[km/h]` | Calculate distance and plot the drive cycle |
| `Fuel Rate[L/hr]` | Calculate estimated fuel used |

The associated Excel vehicle-information file supplies vehicle metadata. It is not a pump receipt.

**6. What did we supply, and what did we find, for VED?**

**Supplied:** recorded times, speeds and fuel rates for one trip.

**Calculated:** fuel consumed, distance travelled, consumption per 100 km, and the effect of using fewer readings.

The program converts elapsed milliseconds to hours:

```text
Elapsed hours = (timestamp - first timestamp) / 3,600,000
```

It applies the trapezoidal rule to fuel rate against time, and separately to speed against time.

| Calculated output | Result |
|---|---:|
| Estimated fuel used | **0.565476 L** |
| Distance travelled | **3.206 km** |
| Implied consumption | **17.638 L/100 km** |

The last result comes from:

```text
Consumption per 100 km = estimated litres / distance in km × 100
                       = 0.5654757 / 3.206 × 100
                       ≈ 17.638 L/100 km
```

This is the consumption implied by this short trip. It is not a claim about the vehicle's average consumption over all journeys.

**Purpose of this example:** show that our method processes real recorded vehicle data and produces a fuel estimate.

There is no matching purchase record for this VED trip. We cannot say that 0.565476 L was verified against a receipt.

**7. Show me an actual trapezoid from our VED readings**

These are the first two readings from our selected real trip:

| Elapsed time | Fuel rate |
|---|---:|
| 0 seconds | 7.8 L/h |
| 0.5 seconds | 7.8 L/h |

The program calculates:

```text
Average fuel rate = (7.8 + 7.8) / 2 = 7.8 L/h
Elapsed time      = 0.5 / 3600 hours
Fuel contribution = 7.8 × 0.5 / 3600
                  = 0.00108333 L
```

That is the first trapezoid's contribution. Because both rates happen to be equal, this particular shape is a rectangle, which the same rule handles.

The next interval uses the second and third readings. The process continues through all 470 intervals.

**Adding all 470 fuel contributions gives 0.565476 L. That is what the trapezoidal rule achieved on this real trip.**

Open [fuel_consumption_data_table.csv](outputs/results/fuel_consumption_data_table.csv). Its `Trapezoid contribution (L)` column shows these small amounts.

The first row has no previous reading, so its interval and contribution are empty or displayed as `NaN`. That is expected. The 9 recorded zero fuel rates are retained as valid observations, not discarded as missing data.

**8. What do the VED graph and sampling table mean?**

Open [the VED graph](outputs/graphs/drive_cycle_speed_fuel_rate.png).

- Top panel: vehicle speed during the recorded trip.
- Bottom panel: recorded fuel rate during the same trip.
- Horizontal axis: elapsed minutes.
- The fuel total comes from adding the trapezoid areas under the fuel-rate curve, using consistent time units.

We also repeat the estimate using fewer readings. “Stride 5” means selecting every fifth reading, while retaining the endpoints.

| Selected readings | Fuel estimate |
|---|---:|
| All 471 readings | 0.565476 L |
| Stride 5, giving 95 readings | 0.584297 L |

These differ by about 0.018821 L, or **3.3283%** of the all-reading estimate.

This shows **sampling sensitivity**: the answer changes when we keep fewer observations. It is not an error measured against fuel purchased. The all-reading estimate is a baseline, not an exact known truth.

The differences do not decrease smoothly for every stride. Taking fewer points can capture or miss sharp fuel-rate peaks differently.

---

**9. REAL DATA B: What is the Opel dataset?**

This is a separate public dataset published by **Pedro Cuisinier / pedro2025**, containing Opel Corsa vehicle logs and owner-reported pump-refill history:

[Public Opel dataset](https://www.kaggle.com/datasets/pedro2025/obd2-panel-opel-2012).

These are not observations collected by our group. They are not the same vehicle or journey as the VED case.

The downloaded main telemetry file contains 998,036 rows, and the refill table contains 28 records. Our importer selects one matching interval:

| Item | Selected interval |
|---|---|
| Published opening refill date | 22 September 2025 |
| Published closing refill date | 4 November 2025 |
| Telemetry tank ID | 9 |
| Matching refill-table ID | 11 |
| Selected recorded readings | 34,038 |
| Logging sessions | 24 |
| Selected readings dropped or interpolated | 0 |

The source uses different numbering for telemetry tanks and refill records. The importer checks their mapping using source documentation, dates and consistency checks. It chooses the earliest interval that passes its declared checks, not the interval closest to the pump result.

**10. What exactly did we supply for the Opel comparison?**

We supplied two matching inputs:

| File | What it tells the program |
|---|---|
| [trip_log.csv](data/collected/trip_log.csv) | Recorded times, speeds and estimated fuel rates for the selected interval |
| [refuel.csv](data/collected/refuel.csv) | Matching published refill of **36.22 L** and source-reported distance of **622.4 km** |

The source fuel rate is estimated from **mass air flow**, meaning how much air enters the engine. The source then applies short-term and long-term fuel-trim corrections, which are adjustments derived from engine-control readings.

We use the source column named `REAL_FUEL_USAGE_ML_MIN`. Despite the word `REAL`, this is a **model-derived fuel-rate estimate**, not a direct fuel-flow meter measurement.

Our conversion is:

```text
Fuel rate in L/h = source fuel rate in ml/min × 0.06
```

For example, the first source rate is 8.6 ml/min:

```text
8.6 × 0.06 = 0.516 L/h
```

We do not change the rates to make the result match the pump refill.

**11. How did trapezoids work on these real Opel readings?**

The first two converted readings are:

| Elapsed time | Speed | Fuel rate |
|---|---:|---:|
| 0 seconds | 0 km/h | 0.516 L/h |
| 1.200542 seconds | 0 km/h | 0.552 L/h |

The first fuel contribution is approximately:

```text
Average rate = (0.516 + 0.552) / 2 = 0.534 L/h
Fuel used    = 0.534 × 1.200542 / 3600
             ≈ 0.00017808 L
```

Even though speed is zero, the recorded rate is positive. A stationary vehicle can use fuel while idling.

The program repeats this trapezoidal calculation between neighbouring readings **within each logging session**, then adds the session totals.

There are 34,038 readings across 24 sessions. This gives 34,014 within-session trapezoids. Their fuel contributions add up to **35.510696 L**.

We do not draw a trapezoid across the long time gaps between sessions. There are no readings showing what happened during those gaps, so treating one reading as connected to another many hours later would invent consumption information.

The logs contain about **11.33 hours of recorded session time**, spread across the much longer refill period. The excluded gaps are unobserved; they are not independently verified as engine-off periods.

**12. What result did we get, and what did we find?**

After adding the Opel fuel trapezoids, we compare the estimate with the published pump refill:

| Quantity | Result |
|---|---:|
| Estimated fuel from logged readings | **35.510696 L** |
| Owner-reported matching pump refill | **36.220000 L** |
| Estimate minus refill | **−0.709304 L** |
| Absolute difference | **0.709304 L** |
| Difference relative to pump litres | **1.958321%** |
| Distance calculated from speed | **622.410838 km** |
| Source-reported distance | **622.4 km** |

The percentage is:

```text
Absolute difference = |35.510696 - 36.22| ≈ 0.709304 L
Percentage          = 0.709304 / 36.22 × 100 ≈ 1.958321%
```

**What we found:** the estimate from the logged, corrected fuel rates is approximately **0.71 L below** the published refill, a difference of about **1.96%**.

We also report the source's uncorrected MAF-rate estimate:

| Rate used | Integrated fuel | Difference from pump litres |
|---|---:|---:|
| Uncorrected source MAF estimate | 32.740455 L | 9.606696% |
| Source MAF estimate with fuel-trim corrections | 35.510696 L | 1.958321% |

The corrected source rates give a closer result for this interval. We did not fit a new correction to the pump value, and this does not prove the same improvement for every vehicle or interval.

**13. What does the real-data comparison establish, and what remains uncertain?**

We established that the program can:

- Read and validate recorded vehicle observations.
- Use trapezoids to turn changing fuel rates into estimated litres.
- Calculate distance separately from speed readings.
- Compare the Opel estimate with matching published pump-refill information.
- Produce reproducible tables and graphs.

The 1.958321% difference is **not purely trapezoidal-rule error**. It can include fuel-rate model uncertainty, sampling effects, pump refill variation and incomplete recording coverage.

The source does not supply receipt images or absolute odometer readings. We keep those missing fields blank. Its reported distance is a consistency check; its independent origin is not established, and a close distance match does not prove complete driving or idling coverage.

The source table also contains `Trapez_l`, around 35.511 L for this interval. That is already a calculated integral. We use it only to reconcile source mapping. **Our pump comparison uses `Refueling = 36.22 L`, not `Trapez_l`.**

We can describe this as a comparison with **published owner-reported pump litres**. We cannot describe it as independently authenticated receipts or verified complete coverage of a delivery run.

**14. What do the real-data graphs tell us?**

Open [the Opel graph](outputs/graphs/own_route_speed_fuel_rate.png).

| Panel | What it means |
|---|---|
| Speed line | How the vehicle moved during recorded sessions |
| Fuel-rate line | How its estimated instantaneous consumption changed |
| Two bars | Our integrated estimate beside the published refill litres |

The line graphs use cumulative logged-session time. Long gaps between sessions are excluded from this displayed time axis, as the axis label states.

The bars show **35.510696 L versus 36.22 L**. They compare two totals. They are separate from the small trapezoids used to calculate the estimate.

**15. What does each REAL-DATA CSV do?**

Files that already hold observations or refill records are **inputs**. Files the program writes after calculating are **outputs**.

| CSV or group | Input/output | Purpose |
|---|---|---|
| `data/original/VED_DynamicData/VED_*_week.csv` | Input | The 54 weekly VED files. Our current analysis selects one trip from `VED_180808_week.csv`. The other weekly files are retained, not combined into the selected-trip result. |
| `data/external/opel_corsa/raw/dataset.csv` | Input to importer | Original large Opel telemetry file. The importer selects and converts the matching interval from this. It is ignored by Git. |
| `data/external/opel_corsa/raw/refueling_history.csv` | Input to importer | Original published refill table used to identify the matching record and pump volume. |
| `data/external/opel_corsa/refueling_history.csv` | Preserved source copy | Small copy of that original refill table, retained for traceability. It is not another independent dataset. |
| `data/external/opel_corsa/interval_audit.csv` | Importer output | Checks, eligibility and exclusion reasons for candidate telemetry intervals. Explains why an interval was selected. |
| `data/external/opel_corsa/raw/reverse_engineering_obd2.csv` | Supporting source file | Additional OBD diagnostic observations supplied with the download. Not used to produce our main selected-interval estimate. |
| `data/external/opel_corsa/raw/reverse_engineering_peakcanbus.csv` | Supporting source file | Large low-level CAN message log supplied with the download. Not used for our main fuel calculation. |
| `data/collected/trip_log.csv` | Input to analysis | Converted selected Opel readings. This folder name does not mean our group personally collected these observations. |
| `data/collected/refuel.csv` | Input to analysis | One matching published refill record. Supplies 36.22 L for the comparison. |
| `outputs/results/fuel_consumption_data_table.csv` | VED output | All 471 selected VED readings, elapsed time, interval widths and individual fuel trapezoid contributions. |
| `outputs/results/fuel_consumption_results.csv` | VED output | Main VED fuel, distance and L/100 km totals. |
| `outputs/results/trapezoidal_convergence.csv` | VED output | Estimates using different sampling strides and their differences from the all-reading baseline. This measures sampling sensitivity. |
| `outputs/results/own_route_validated_readings.csv` | Opel output | Simplified, validated time/speed/rate readings used for integration. The filename is historical; this currently holds public Opel records, not our own collection. |
| `outputs/results/fuel_actual_comparison.csv` | Opel output | Estimated fuel, published pump litres, differences, distance comparison and gap information. |
| `outputs/results/opel_rate_model_comparison.csv` | Opel output | Side-by-side uncorrected and corrected source-rate estimates compared with the same pump volume. |

The original large Opel raw files are not required for ordinary runs: the converted inputs are included. The raw files are needed if we want to rebuild the conversion.

Important columns in `trip_log.csv`:

| Column | Meaning |
|---|---|
| `segment` | Logging-session number; integrate within the same session only |
| `time_s` | Elapsed seconds from the first selected reading |
| `speed_kmh` | Recorded speed |
| `fuel_rate_lph` | Converted corrected source fuel-rate estimate used for the main calculation |
| `fuel_economy_l_per_100km` | Alternative input supported by the program; blank here because L/h rates are supplied |
| `uncorrected_fuel_rate_lph` | Converted source rate before the fuel-trim correction, retained for comparison |
| `source_timestamp` | Original recorded timestamp |
| `source_dataset_segment_id` | Original telemetry tank ID |
| `source_segment_file` | Original session-file identifier |
| `source_csv_row` | Row reference in the original source CSV |
| `source_corrected_ml_min` | Original corrected rate before unit conversion |

Important columns in `refuel.csv`:

| Column | Meaning |
|---|---|
| `date` | Closing published refill date |
| `litres_to_refill` | Published pump litres: 36.22 |
| `distance_km` | Source-reported distance between refills: 622.4 |
| `source_reference` | Identifies the actual public refill record |
| `odometer_start_km`, `odometer_end_km`, `receipt_number` | Blank because the source does not supply these values |

**16. What are the other important files?**

| File | Purpose |
|---|---|
| `fuel_analysis.py` | Main real-data validation, trapezoidal integration and comparison functions; also calls the separate simulation when run as a script |
| `download_public_dataset.py` | Downloads or inspects the public source archive; it does not by itself complete conversion |
| `import_opel_data.py` | Checks source intervals, maps refill records and creates converted inputs with provenance |
| `plot_actual_comparison.py` | Draws the real Opel speed/rate and refill-comparison graph |
| `notebooks/Fuel_Consumption_Analysis.ipynb` | Walks through the calculations, tables, graphs and discussion |
| `gui/app.py` | Desktop control panel; it calls the existing workflow rather than inventing another numerical method |
| `gui/workflow.py` | Runs background GUI jobs |
| `data/collected/provenance.json` | Records where the Opel data came from, how it was converted and its limitations; hashes help detect changes to converted files |
| `data/external/opel_corsa/inventory.json` | Source archive checksum, downloaded-file names, columns and row counts |
| `tests/` | Controlled software checks for calculations, validation, importing and GUI worker behaviour |

**17. How do we demonstrate the real-data flow?**

Launch the GUI from the project folder:

```bash
./gui/run_gui.sh
```

Open **Real data** and click **Calculate real examples**. This calculates the two real cases and their graphs. Simulation has its own separate tab and button. In **Tools → Check the project**, you can also run the complete demonstration and optionally execute the notebook. For custom comparison CSVs, leave notebook execution unchecked because the notebook documents the bundled public datasets.

Demonstrate in this order:

1. In **Real data**, choose a real example and read its **Answer** cards. Explain the VED estimate and the separate Opel purchase comparison.
2. Open **Data & tables** and inspect the VED individual fuel amounts: these are the trapezoid contributions.
3. Choose the refill example and its fuel-estimate-versus-refill table: show 35.510696 L and 36.22 L.
4. Open **Graphs** to view the drive cycles and comparison bars. Choose the first-five-trapezoids graph to show the actual shaded areas.
5. Open **Tools → Check the project** to run software checks; their detailed output is in **Tools → Activity log**. Software checks are not proof of complete physical logging coverage.
6. Open Jupyter from **Tools → Notebook** if the examiner wants the detailed calculation steps.

A simple way to explain the real-data work:

> We supplied recorded times, speeds and fuel rates. Our program estimated the fuel used between each pair of readings with the trapezoidal rule, then added the amounts. The VED trip gave about 0.565 L. In a separate public Opel example, the logged rates gave about 35.51 L, compared with a published refill of 36.22 L. Their difference was about 1.96%, with model and recording limitations.

---

**18. FINALLY: the separate SIMULATED example**

Everything in this section is generated from our own declared teaching formulas. It is not recorded vehicle data and has no pump receipt.

**Why include it?**

For the real datasets, we do not know the exact continuous fuel consumption at every instant. A pump comparison also includes real-world uncertainty. We therefore create a mathematical example whose exact integral we can calculate independently.

Then we ask:

> Can our trapezoidal calculation get close to that exact mathematical answer?

**What did we generate?**

A 20-minute delivery-style cycle with:

- Four driving legs, each lasting 240 seconds.
- A 60-second engine-on idle period after each leg.
- A declared speed formula that rises and falls during each leg.
- A declared fuel-rate formula related to that simulated speed.
- Readings every 5 seconds, including the driving/idling boundaries.

For a driving leg, `u` is elapsed leg time divided by 240:

```text
Simulated speed:     v = 4 × 40 × u × (1 - u)        km/h
Simulated fuel rate: q = 0.8 + 0.07 × v + 0.001 × v² L/h
At idle:             v = 0 km/h, q = 0.8 L/h
```

These are assumptions for a controlled example, not a calibrated model of the real VED or Opel vehicle.

**Where do trapezoids work here?**

They work on pairs of generated time/fuel-rate readings, using exactly the same integration function as the real-data calculations.

| Simulation result | Value |
|---|---:|
| Exact integral of our declared model | **0.992 L** |
| Trapezoidal estimate using 5-second samples | **0.991783908 L** |
| Absolute numerical error | **0.000216092 L** |
| Relative numerical error | **0.0217835%** |

The exact 0.992 L comes from integrating the declared formulas mathematically. It is not a pump purchase and is not obtained by relabelling the trapezoid estimate.

We also try different sample intervals:

| Sampling interval | Fuel estimate | Numerical error |
|---|---:|---:|
| 60 seconds | 0.960000 L | 3.225806% |
| 30 seconds | 0.984167 L | 0.789651% |
| 15 seconds | 0.990052 L | 0.196363% |
| 5 seconds | 0.991784 L | 0.021783% |
| 1 second | 0.991991 L | 0.000871% |

**What we found:** finer sampling reduces the numerical error for this controlled model.

**Which simulation files do what?**

| File | Purpose |
|---|---|
| `simulated_route.py` | Defines the artificial cycle, generates samples and calculates its exact reference totals |
| `data/simulated/drive_cycle.csv` | Generated time, speed, fuel-rate and phase readings; 241 rows at 5-second sampling |
| `data/simulated/model.json` | Declared formulas, parameters, units and exact reference totals |
| `outputs/results/simulated_fuel_validation.csv` | Simulated fuel/distance estimates, exact references and numerical errors |
| `outputs/results/simulated_convergence.csv` | How numerical error changes with the sampling interval |
| `plot_simulation.py` | Creates the simulation graph |
| `outputs/graphs/simulated_delivery_route.png` | Simulated speed/rate plots and numerical-error graph |

The simulation does not feed values into either real-data estimate. It does not supply a missing receipt or prove the real vehicle model is accurate.

Our three separate findings are:

| Case | What we supplied | What we obtained | What it demonstrates |
|---|---|---|---|
| Real VED trip | Recorded times, speeds and fuel rates | 0.565476 L over 3.206 km | Integration of real recorded data |
| Real public Opel interval | Logged model-derived rates plus matching published refill | 35.510696 L versus 36.22 L, a 1.958321% difference | Comparison with published real-world pump information |
| Simulated cycle | Generated readings plus an independently calculated exact model integral | 0.991784 L versus exact 0.992 L | Numerical accuracy against a known mathematical answer |
