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
