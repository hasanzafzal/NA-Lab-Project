# Published Opel telemetry and matching refill

These files contain converted public records, not measurements collected by our group. Source: Pedro Cuisinier (pedro2025), https://www.kaggle.com/datasets/pedro2025/obd2-panel-opel-2012.

Selected period: 2025-09-22 to 2025-11-04; telemetry tank 9, refill ID 11 (source row Lp 9); 34,038 readings in 24 logging sessions. `trip_log.csv` retains every selected reading and adds source timestamp, session, row number and original corrected-rate value for traceability. No selected samples are dropped or interpolated.

- `time_s`: elapsed seconds from the first recorded timestamp.
- `segment`: actual logging-session boundary; gaps are unobserved, not verified engine-off. Integrate separately within each session.
- `fuel_rate_lph`: source `REAL_FUEL_USAGE_ML_MIN` multiplied by 0.06. This is a MAF estimate with STFT/LTFT corrections, not a directly measured flow rate.
- `uncorrected_fuel_rate_lph`: original uncorrected MAF rate converted with the same units.
- `refuel.csv`: closing date, genuine published `Refueling` volume (36.22 L), source-reported distance (622.4 km), and public record reference. Absolute odometers and receipt number are blank because the source does not supply them.
- `provenance.json`: source definitions, selection rule, hashes and limitations. Loader verifies converted CSV hashes to prevent accidentally using stale provenance.

Run `python3 fuel_analysis.py`, or Run All in the notebook. To rebuild from original downloaded files, run `python3 import_opel_data.py`. Imported fuel is 35.510696 L; observed difference is 1.958321% of published pump litres. Complete driving/idling coverage is not independently verified. Distance agreement is only a consistency check; receipt images are not included. This spans multiple journeys, not a confirmed delivery run.

## Replacing with your own collection

Use a separate directory and the CLI `--help` options. Record all driving and idling between two full refills and retain the closing pump receipt. Core log columns are `segment,time_s,speed_kmh,fuel_rate_lph,fuel_economy_l_per_100km`; use direct L/h at idle. Timestamps must be globally increasing and segments need at least two samples. Manual segment breaks declare genuine engine-off periods only.

Refill fields are `date,litres_to_refill,odometer_start_km,odometer_end_km,receipt_number`. The loader also accepts a source-reported positive `distance_km` instead of absolute odometers, and a `source_reference` instead of a receipt number. Never invent missing identifiers or odometers. Do not reuse the public-data provenance for a different collection.
