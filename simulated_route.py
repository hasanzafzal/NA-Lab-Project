"""Reproducible SIMULATED delivery cycle; no measured fuel or receipts."""

import json
from pathlib import Path

from fuel_analysis import ROOT, composite_trapezoidal, write_csv

LEGS = 4
DRIVE_S = 240
IDLE_S = 60
MAX_SPEED_KMH = 40
IDLE_LPH = 0.8
LINEAR = 0.07
QUADRATIC = 0.001
DURATION_S = LEGS * (DRIVE_S + IDLE_S)


def model(time_s):
    """Toy model, not calibrated to a particular real vehicle.

    For each driving leg u is elapsed leg time / 240 seconds:
    v = 4 * 40 * u * (1-u), q = 0.8 + 0.07*v + 0.001*v^2.
    The following 60 seconds are engine-on idling (v=0, q=0.8).
    """
    if not 0 <= time_s <= DURATION_S:
        raise ValueError("Time must be within the simulated cycle.")
    local = time_s % (DRIVE_S + IDLE_S)
    if local >= DRIVE_S or time_s == DURATION_S:
        return 0.0, IDLE_LPH, "idle"
    u = local / DRIVE_S
    speed = 4 * MAX_SPEED_KMH * u * (1 - u)
    rate = IDLE_LPH + LINEAR * speed + QUADRATIC * speed**2
    return speed, rate, "driving"


def exact_totals():
    # Over u in [0,1], integral v du = 2*V/3 and integral v^2 du = 8*V^2/15.
    # These closed-form integrals are independent of sampled trapezoid sums.
    distance = LEGS * DRIVE_S * (2 * MAX_SPEED_KMH / 3) / 3600
    fuel = (IDLE_LPH * DURATION_S
            + LINEAR * LEGS * DRIVE_S * (2 * MAX_SPEED_KMH / 3)
            + QUADRATIC * LEGS * DRIVE_S * (8 * MAX_SPEED_KMH**2 / 15)) / 3600
    return fuel, distance


def sample_cycle(step_s=5):
    if not isinstance(step_s, int) or isinstance(step_s, bool) or step_s <= 0:
        raise ValueError("Sampling step must be a positive integer in seconds.")
    times = set(range(0, DURATION_S + 1, step_s)) | {DURATION_S}
    # Always retain all driving/idling boundaries, even for a non-divisor step.
    for leg in range(LEGS):
        start = leg * (DRIVE_S + IDLE_S)
        times.update([start, start + DRIVE_S, start + DRIVE_S + IDLE_S])
    rows = []
    for time in sorted(times):
        speed, rate, phase = model(time)
        rows.append({"time_s": time, "speed_kmh": speed,
                     "fuel_rate_lph": rate, "phase": phase})
    return rows


def estimate(rows):
    hours = [r["time_s"] / 3600 for r in rows]
    fuel = composite_trapezoidal(hours, [r["fuel_rate_lph"] for r in rows])
    distance = composite_trapezoidal(hours, [r["speed_kmh"] for r in rows])
    return fuel, distance


def analyse_simulation(root=ROOT):
    root = Path(root)
    folder = root / "data/simulated"
    folder.mkdir(parents=True, exist_ok=True)
    rows = sample_cycle(5)
    fuel, distance = estimate(rows)
    reference_fuel, reference_distance = exact_totals()
    summary = [
        {"quantity": "Simulated trapezoidal fuel estimate (5 s samples)", "value": fuel, "unit": "L"},
        {"quantity": "Simulated analytical fuel reference", "value": reference_fuel, "unit": "L"},
        {"quantity": "Simulated fuel absolute numerical error", "value": abs(fuel-reference_fuel), "unit": "L"},
        {"quantity": "Simulated fuel relative numerical error", "value": 100*abs(fuel-reference_fuel)/reference_fuel, "unit": "%"},
        {"quantity": "Simulated distance from speed integral", "value": distance, "unit": "km"},
        {"quantity": "Simulated analytical distance reference", "value": reference_distance, "unit": "km"},
    ]
    convergence = []
    for step in [60, 30, 15, 5, 1]:
        samples = sample_cycle(step)
        value, _ = estimate(samples)
        convergence.append({"dataset_kind": "SIMULATED", "step_s": step,
                            "samples": len(samples), "fuel_estimate_l": value,
                            "analytical_reference_l": reference_fuel,
                            "absolute_numerical_error_l": abs(value-reference_fuel),
                            "relative_numerical_error_percent": 100*abs(value-reference_fuel)/reference_fuel})
    metadata = {
        "dataset_kind": "SIMULATED",
        "source": "Generated deterministically by simulated_route.py; not measured or VED data.",
        "purpose": "Controlled numerical validation, not a fuel-purchase measurement.",
        "model": "For each driving leg: u=elapsed_leg_s/240, v=4*40*u*(1-u); q=0.8+0.07*v+0.001*v^2. Stops: v=0, q=0.8.",
        "units": {"time": "s", "speed": "km/h", "fuel_rate": "L/h"},
        "assumptions": ["4 legs, each 240 s driving followed by 60 s engine-on idling.",
                        "Toy speed/fuel relationship chosen for a tractable exact integral; not vehicle-calibrated.",
                        "No random noise or sensor bias, isolating numerical integration error.",
                        "No receipt, real purchase, or independent field measurement is represented."],
        "duration_s": DURATION_S, "driving_legs": LEGS,
        "driving_s_per_leg": DRIVE_S, "idling_s_per_stop": IDLE_S,
        "max_speed_kmh": MAX_SPEED_KMH, "sample_step_s": 5,
        "sample_count": len(rows),
        "reference_derivation": "integral(v du)=2V/3; integral(v^2 du)=8V^2/15. Integrate the constant idle term over the whole duration and the speed terms only over driving legs; divide seconds by 3600.",
        "analytical_fuel_l": reference_fuel, "analytical_distance_km": reference_distance,
    }
    write_csv(folder / "drive_cycle.csv", rows, list(rows[0]))
    (folder / "model.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    results = root / "outputs/results"
    write_csv(results / "simulated_fuel_validation.csv", summary, ["quantity", "value", "unit"])
    write_csv(results / "simulated_convergence.csv", convergence, list(convergence[0]))
    return {"records": rows, "summary": summary, "convergence": convergence, "metadata": metadata}


if __name__ == "__main__":
    result = analyse_simulation()
    print("SIMULATED validation only — not actual fuel purchased.")
    for row in result["summary"]:
        print(f"{row['quantity']}: {row['value']:.9f} {row['unit']}")
