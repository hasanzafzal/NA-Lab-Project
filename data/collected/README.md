# Collecting data for the actual-fuel comparison

Fill in the two CSV files in this folder with real readings, then run the notebook again.

## Procedure

1. Fill the tank until the pump nozzle clicks off. Note the odometer reading.
2. Drive the delivery route and log readings until you are back at the pump.
3. Fill the tank again the same way, ideally at the same pump. The litres added are the actual fuel used. Keep the receipt.

Log **all** driving and idling between the two fills, including the drive from and to the pump. Choose a long route: pump cut-off varies from fill to fill, so a few litres or less gives a large error.

## `trip_log.csv`, one row per reading

| Column | What to enter |
|---|---|
| `segment` | 1 for the first stretch. Add 1 each time you restart after switching the engine off |
| `time_s` | Seconds since logging began |
| `speed_kmh` | Speed from GPS or OBD-II |
| `fuel_rate_lph` | Fuel rate in L/h, if the device shows it |
| `fuel_economy_l_per_100km` | Only if there is no L/h value. Leave `fuel_rate_lph` blank |

When the vehicle is stationary, L/100 km has no meaning, so enter `fuel_rate_lph` for those rows.

If an OBD-II reader gives only mass air flow (MAF, g/s), a petrol engine's fuel rate is approximately `MAF * 3600 / (14.7 * 745)` L/h. This does not work for diesel.

## `refuel.csv`, one row

Date, litres added at the second fill, both odometer readings and the receipt number.


## Validation and running

Keep `time_s` strictly increasing across the entire log; do not reset it when
starting a new segment. Each segment needs at least two readings, including
its engine-on boundaries. Use segment breaks only for genuine engine-off
periods, not for missing measurements while the engine is running.

Supply finite, nonnegative speeds and fuel readings. A recorded zero fuel
rate is kept as zero. Positive refill litres, increasing odometers, an ISO
date (`YYYY-MM-DD`) and a receipt reference are required. Both CSVs must
cover the same full-to-full period. Do not compare your receipt with the
unrelated VED trip, and do not use a vehicle's cumulative average L/100 km
as instantaneous fuel consumption.

Run `python3 fuel_analysis.py` from the repository root, or Run All in the
notebook. The comparison uses all route readings and reports both fuel and
speed/odometer distance differences, plus sampling gaps. A large distance
difference or sampling gap calls for inspecting coverage; the code does
not prove that every engine-on moment was logged. Full-to-full pump
repeatability also contributes to the observed fuel difference.

The files currently contain headers only. Until measured readings and a
matching refill record are entered, the result stays **pending**. Synthetic
values in unit tests are strictly software checks, not project measurements.
