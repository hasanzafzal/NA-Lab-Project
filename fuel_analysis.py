"""Fuel integration and refill comparison. Uses only the Python standard library."""

import argparse
import csv
import hashlib
import json
import math
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parent
LOG_COLUMNS = {"segment", "time_s", "speed_kmh", "fuel_rate_lph", "fuel_economy_l_per_100km"}
REFUEL_COLUMNS = {"date", "litres_to_refill", "odometer_start_km", "odometer_end_km", "receipt_number"}
REFUEL_CORE_COLUMNS = {"date", "litres_to_refill"}


def finite_number(value, label, minimum=None):
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError(f"{label}: enter a finite number.") from error
    if not math.isfinite(result):
        raise ValueError(f"{label}: NaN and infinity are not allowed.")
    if minimum is not None and result < minimum:
        raise ValueError(f"{label}: must be at least {minimum}.")
    return result


def validate_samples(time, values, *, nonnegative=False):
    try:
        time = list(time)
        values = list(values)
    except TypeError as error:
        raise ValueError("time and values must be one-dimensional sequences.") from error
    if len(time) != len(values) or len(time) < 2:
        raise ValueError("time and values need the same length and at least two points.")
    time = [finite_number(v, f"Time at index {i}") for i, v in enumerate(time)]
    values = [finite_number(v, f"Value at index {i}", 0 if nonnegative else None)
              for i, v in enumerate(values)]
    if any(b <= a for a, b in zip(time, time[1:])):
        raise ValueError("Time must be strictly increasing; duplicate timestamps are invalid.")
    return time, values


def composite_trapezoidal(time, values):
    time, values = validate_samples(time, values)
    try:
        result = math.fsum((b - a) * (u / 2 + v / 2)
                           for a, b, u, v in zip(time, time[1:], values, values[1:]))
    except (OverflowError, ValueError) as error:
        raise ValueError("Integral overflowed; check the units and input values.") from error
    if not math.isfinite(result):
        raise ValueError("Integral is not finite; check the input values.")
    return result


def subsample_indices(size, stride):
    if not isinstance(size, int) or not isinstance(stride, int) or size < 2 or stride < 1:
        raise ValueError("size must be at least two and stride a positive integer.")
    return sorted(set(range(0, size, stride)) | {size - 1})


def read_records(path, required):
    path = Path(path)
    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not required <= set(reader.fieldnames or []):
            missing = sorted(required - set(reader.fieldnames or []))
            raise ValueError(f"{path.name}: missing columns {missing}.")
        rows = list(reader)
    if any(None in row for row in rows):
        raise ValueError(f"{path.name}: a row has more fields than the header.")
    return rows


def prepare_route(log_rows, refuel_rows, *, gap_interpretation="declared_engine_off"):
    """Validate one complete full-tank-to-full-tank period, then compare totals.

    Segment boundaries exclude gaps. Their interpretation is either declared
    engine-off time or unobserved logging gaps, depending on provenance.
    Samples stay in logging order so timestamp resets cannot be concealed.
    """
    if not log_rows and not refuel_rows:
        return None
    if not log_rows or not refuel_rows:
        raise ValueError("Provide BOTH route readings and the matching refill record.")
    if len(refuel_rows) != 1:
        raise ValueError("refuel.csv needs exactly one refill record for this route.")
    if gap_interpretation not in {"declared_engine_off", "unobserved_logging_gaps"}:
        raise ValueError("Unknown interpretation of between-session gaps.")
    refuel = refuel_rows[0]
    if not REFUEL_CORE_COLUMNS <= refuel.keys():
        raise ValueError("The refill record is missing required fields.")
    litres = finite_number(refuel["litres_to_refill"], "litres_to_refill", 0)
    if litres == 0:
        raise ValueError("litres_to_refill must be positive.")
    def supplied(key):
        return refuel.get(key) is not None and str(refuel[key]).strip() != ""
    if supplied("odometer_start_km") or supplied("odometer_end_km"):
        start = finite_number(refuel.get("odometer_start_km"), "odometer_start_km", 0)
        end = finite_number(refuel.get("odometer_end_km"), "odometer_end_km", 0)
        if end <= start:
            raise ValueError("The final odometer reading must exceed the initial reading.")
        reference_distance = end - start
        distance_kind = "odometer_difference"
        if supplied("distance_km") and not math.isclose(
                finite_number(refuel["distance_km"], "distance_km", 0),
                reference_distance, rel_tol=0, abs_tol=1e-6):
            raise ValueError("Reported distance and odometer difference disagree.")
    else:
        reference_distance = finite_number(refuel.get("distance_km"), "distance_km", 0)
        if reference_distance == 0:
            raise ValueError("Distance between refills must be positive.")
        distance_kind = "reported_between_refills"
    try:
        date.fromisoformat(str(refuel["date"]).strip())
    except ValueError as error:
        raise ValueError("Refill date must use YYYY-MM-DD.") from error
    if not supplied("receipt_number") and not supplied("source_reference"):
        raise ValueError("Enter a receipt reference or a published source-record reference.")

    records = []
    segments = []
    seen = set()
    for line, row in enumerate(log_rows, 2):
        if not LOG_COLUMNS <= row.keys():
            raise ValueError(f"trip_log.csv line {line}: missing required fields.")
        segment = finite_number(row["segment"], f"Line {line} segment", 1)
        if not segment.is_integer():
            raise ValueError(f"Line {line}: segment must be a positive integer.")
        segment = int(segment)
        time = finite_number(row["time_s"], f"Line {line} time_s", 0)
        speed = finite_number(row["speed_kmh"], f"Line {line} speed_kmh", 0)
        if records and time <= records[-1]["time_s"]:
            raise ValueError(f"Line {line}: time_s must increase across the whole log; do not reset it.")
        if not records or segment != records[-1]["segment"]:
            if segment in seen or (records and segment <= records[-1]["segment"]):
                raise ValueError(f"Line {line}: segments must occur once each, in increasing order.")
            seen.add(segment)
            segments.append([])
        raw_rate = row["fuel_rate_lph"]
        economy = row["fuel_economy_l_per_100km"]
        # Validate all supplied readings, even when a direct L/h rate takes priority.
        economy = None if economy is None or str(economy).strip() == "" else finite_number(
            economy, f"Line {line} fuel economy", 0)
        if raw_rate is not None and str(raw_rate).strip() != "":
            rate = finite_number(raw_rate, f"Line {line} fuel_rate_lph", 0)
        elif economy is not None and speed > 0:
            rate = finite_number(economy * speed / 100, f"Line {line} converted fuel rate", 0)
        else:
            raise ValueError(f"Line {line}: supply fuel_rate_lph; L/100 km cannot cover idling.")
        record = {"segment": segment, "time_s": time, "speed_kmh": speed, "rate_lph": rate}
        records.append(record)
        segments[-1].append(record)

    fuel = distance = logged_seconds = largest_gap = 0.0
    for segment in segments:
        if len(segment) < 2:
            raise ValueError(f"Segment {segment[0]['segment']} needs at least two readings, including its boundaries.")
        hours = [r["time_s"] / 3600 for r in segment]
        fuel += composite_trapezoidal(hours, [r["rate_lph"] for r in segment])
        distance += composite_trapezoidal(hours, [r["speed_kmh"] for r in segment])
        gaps = [b["time_s"] - a["time_s"] for a, b in zip(segment, segment[1:])]
        logged_seconds += segment[-1]["time_s"] - segment[0]["time_s"]
        largest_gap = max(largest_gap, *gaps)
    elapsed = records[-1]["time_s"] - records[0]["time_s"]
    if not all(math.isfinite(value) for value in [fuel, distance, logged_seconds, elapsed]):
        raise ValueError("Route totals overflowed; check input units and magnitudes.")
    result = {
        "records": records,
        "estimated_fuel_l": fuel,
        "actual_fuel_purchased_l": litres,
        "signed_difference_l": fuel - litres,
        "absolute_difference_l": abs(fuel - litres),
        "relative_difference_percent": abs(fuel - litres) / litres * 100,
        "distance_from_speed_km": distance,
        "reference_distance_km": reference_distance,
        "distance_reference_kind": distance_kind,
        "distance_from_odometer_km": reference_distance if distance_kind == "odometer_difference" else None,
        "distance_difference_percent": abs(distance - reference_distance) / reference_distance * 100,
        "engine_on_logged_s": logged_seconds,
        "logged_session_s": logged_seconds,
        "excluded_gap_s": elapsed - logged_seconds,
        "gap_interpretation": gap_interpretation,
        "excluded_engine_off_s": elapsed - logged_seconds if gap_interpretation == "declared_engine_off" else None,
        "largest_gap_s": largest_gap,
        "initial_unlogged_s": records[0]["time_s"],
        "segment_count": len(segments),
    }
    if any(not math.isfinite(value) for value in result.values() if isinstance(value, (int, float))):
        raise ValueError("Comparison overflowed; check refill amounts and input magnitudes.")
    return result


def load_route_comparison(folder):
    folder = Path(folder)
    provenance_file = folder / "provenance.json"
    provenance = json.loads(provenance_file.read_text(encoding="utf-8")) if provenance_file.exists() else {}
    for name, key in [("trip_log.csv", "converted_trip_log_sha256"),
                      ("refuel.csv", "converted_refuel_sha256")]:
        if provenance.get(key) and file_sha256(folder / name, normalize_crlf=True) != provenance[key]:
            raise ValueError(f"{name} changed after import. Reimport it, or remove the old provenance for new measurements.")
    comparison = prepare_route(read_records(folder / "trip_log.csv", LOG_COLUMNS),
                               read_records(folder / "refuel.csv", REFUEL_CORE_COLUMNS),
                               gap_interpretation=provenance.get("gap_interpretation", "declared_engine_off"))
    if comparison is not None and provenance:
        comparison["provenance"] = provenance
    return comparison


def file_sha256(path, *, normalize_crlf=False):
    """Compute SHA-256 of a file, optionally normalizing CRLF line endings to LF."""
    digest = hashlib.sha256()
    pending_cr = False
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            if normalize_crlf:
                if pending_cr:
                    if not block.startswith(b"\n"):
                        digest.update(b"\r")
                    pending_cr = False
                if block.endswith(b"\r"):
                    pending_cr = True
                    block = block[:-1]
                block = block.replace(b"\r\n", b"\n")
            digest.update(block)
    if pending_cr:
        digest.update(b"\r")
    return digest.hexdigest()


def route_summary_rows(comparison):
    published = comparison.get("provenance", {}).get("reference_kind") == "published_pump_refill"
    distance_label = ("Distance from odometer" if comparison["distance_reference_kind"] == "odometer_difference"
                      else "Source-reported distance between refills")
    gap_label = ("Excluded declared engine-off time" if comparison["gap_interpretation"] == "declared_engine_off"
                 else "Unobserved between-session time excluded (not verified engine-off)")
    labels = [
        ("Estimated fuel (all route readings)", "estimated_fuel_l", "L"),
        ("Published pump-refill volume" if published else "Actual fuel purchased (full-to-full refill)", "actual_fuel_purchased_l", "L"),
        ("Signed difference (estimate minus refill)", "signed_difference_l", "L"),
        ("Absolute difference", "absolute_difference_l", "L"),
        ("Relative difference", "relative_difference_percent", "%"),
        ("Distance from speed integral", "distance_from_speed_km", "km"),
        (distance_label, "reference_distance_km", "km"),
        ("Distance difference", "distance_difference_percent", "%"),
        ("Largest within-segment sampling gap", "largest_gap_s", "s"),
        (gap_label, "excluded_gap_s", "s"),
    ]
    return [{"quantity": label, "value": comparison[key], "unit": unit}
            for label, key, unit in labels]


def write_csv(path, rows, fields):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_route_results(comparison, results_folder):
    results_folder = Path(results_folder)
    output = results_folder / "fuel_actual_comparison.csv"
    normalized = results_folder / "own_route_validated_readings.csv"
    if comparison is None:
        output.unlink(missing_ok=True)
        normalized.unlink(missing_ok=True)
        return
    write_csv(output, route_summary_rows(comparison), ["quantity", "value", "unit"])
    write_csv(normalized, comparison["records"], ["segment", "time_s", "speed_kmh", "rate_lph"])


def load_ved_trip(root=ROOT, vehicle_id="119", trip_id="1025"):
    """Load and validate a single VED trip sorted by strictly nonnegative timestamps."""
    root = Path(root)
    path = root / "data/original/VED_DynamicData/VED_180808_week.csv"
    vehicle_key = str(vehicle_id)
    trip_key = str(trip_id)
    selected = []
    with path.open(newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            if row["VehId"] == vehicle_key and row["Trip"] == trip_key:
                selected.append(row)
    if not selected:
        raise ValueError(f"VED vehicle {vehicle_key}, trip {trip_key} was not found.")
    selected.sort(key=lambda row: finite_number(row["Timestamp(ms)"], "VED timestamp", 0))
    timestamps = [finite_number(row["Timestamp(ms)"], "VED timestamp", 0) for row in selected]
    speed = [finite_number(row["Vehicle Speed[km/h]"], "VED speed", 0) for row in selected]
    rate = [finite_number(row["Fuel Rate[L/hr]"], "VED fuel rate", 0) for row in selected]
    return path, timestamps, speed, rate


def analyse_ved(root=ROOT):
    root = Path(root)
    _, timestamps, speed, rate = load_ved_trip(root)
    time = [(value - timestamps[0]) / 3_600_000 for value in timestamps]
    fuel = composite_trapezoidal(time, rate)
    distance = composite_trapezoidal(time, speed)
    if fuel <= 0 or distance <= 0:
        raise ValueError("The selected VED trip must have positive fuel and distance totals.")
    rows = []
    for stride in [20, 10, 5, 2, 1]:
        idx = subsample_indices(len(time), stride)
        estimate = composite_trapezoidal([time[i] for i in idx], [rate[i] for i in idx])
        rows.append({"stride": stride, "samples": len(idx), "estimate_L": estimate,
                     "absolute_difference_L": abs(estimate - fuel),
                     "relative_difference_percent": 100 * abs(estimate - fuel) / fuel})
    results = root / "outputs/results"
    write_csv(results / "trapezoidal_convergence.csv", rows, list(rows[0]))
    summary = [{"quantity": "Primary estimate (all readings)", "value": fuel, "unit": "L"},
               {"quantity": "Distance from speed integral", "value": distance, "unit": "km"},
               {"quantity": "Consumption per 100 km", "value": fuel / distance * 100, "unit": "L/100 km"}]
    write_csv(results / "fuel_consumption_results.csv", summary, ["quantity", "value", "unit"])
    table = []
    for i in range(len(time)):
        interval = time[i] - time[i-1] if i else ""
        contribution = interval * (rate[i-1] / 2 + rate[i] / 2) if i else ""
        table.append({"Time (h)": time[i], "Vehicle Speed[km/h]": speed[i],
                      "Fuel Rate[L/hr]": rate[i], "Interval (h)": interval,
                      "Trapezoid contribution (L)": contribution})
    write_csv(results / "fuel_consumption_data_table.csv", table, list(table[0]))
    return fuel, distance, len(time)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collected-dir", type=Path, default=ROOT / "data/collected")
    args = parser.parse_args()
    print("\n=== VED: SHORT RECORDED TRIP ===")
    fuel, distance, count = analyse_ved()
    print(f"VED primary estimate: {fuel:.6f} L, using all {count} readings.")
    print(f"Distance: {distance:.6f} km. This is not a purchased-fuel measurement.")
    comparison = load_route_comparison(args.collected_dir)
    write_route_results(comparison, ROOT / "outputs/results")
    title = ("OPEL: PUBLISHED REFILL COMPARISON" if comparison and
             comparison.get("provenance", {}).get("reference_kind") == "published_pump_refill"
             else "ROUTE: REFILL COMPARISON")
    print(f"\n=== {title} ===")
    if comparison is None:
        print("PENDING: both collected CSVs are empty. No measured fuel comparison is claimed.")
    else:
        for row in route_summary_rows(comparison):
            print(f"{row['quantity']}: {row['value']:.6f} {row['unit']}")
        if comparison.get("provenance"):
            print(comparison["provenance"].get("coverage_note", "Check source coverage."))
        else:
            print("Check complete fill-to-fill coverage and every declared engine-off boundary.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        raise SystemExit(f"Input error: {error}")
