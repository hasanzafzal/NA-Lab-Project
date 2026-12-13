"""Plain-language labels and safe result loading for the desktop views."""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_summary(path):
    if not Path(path).exists():
        return {}
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        values = {}
        for row in csv.DictReader(stream):
            value = float(row['value'])
            if not math.isfinite(value):
                raise ValueError(f'{Path(path).name} contains an invalid result.')
            values[row['quantity']] = (value, row['unit'])
    return values


def comparison_is_current(collected, root=ROOT):
    state = Path(root)/'outputs/gui_run.json'
    try:
        if state.exists():
            return Path(json.loads(state.read_text())['collected_dir']).resolve() == Path(collected).resolve()
        return Path(collected).resolve() == Path(root)/'data/collected'
    except (OSError, ValueError, KeyError, TypeError):
        return False


CASE_NAMES = {'opel': 'Refill comparison · Opel', 'ved': 'Short vehicle trip · VED'}
CASE_TEXT = {
    'opel': ('Real vehicle records + published refill',
             'We add the fuel used between recorded readings, then compare that estimate with the matching pump refill. The fuel rates are estimated from engine measurements. Complete logging coverage is unverified.'),
    'ved': ('Real recorded vehicle trip',
            'We use 471 readings from vehicle 119, trip 1025. They cover about 5.2 minutes. We calculate fuel and distance; this trip has no matching fuel-purchase record.'),
}
FRIENDLY_COLUMNS = {
    'segment': 'Logging session', 'time_s': 'Elapsed time (seconds)',
    'speed_kmh': 'Speed (km/h)', 'rate_lph': 'Fuel rate (L/h)',
    'fuel_rate_lph': 'Fuel rate (L/h)', 'quantity': 'What we measured',
    'value': 'Result', 'unit': 'Unit', 'litres_to_refill': 'Published refill (L)',
    'distance_km': 'Reported distance (km)', 'date': 'Refill date',
    'source_reference': 'Published record reference', 'phase': 'Driving or idling',
    'step_s': 'Seconds between samples', 'samples': 'Number of readings',
    'estimate_L': 'Estimated fuel (L)', 'fuel_estimate_l': 'Estimated fuel (L)',
    'absolute_difference_L': 'Difference from all readings (L)',
    'relative_difference_percent': 'Difference (%)',
    'absolute_numerical_error_l': 'Numerical error (L)',
    'relative_numerical_error_percent': 'Numerical error (%)',
    'analytical_reference_l': 'Exact model fuel (L)',
    'Time (h)': 'Elapsed time (hours)', 'Vehicle Speed[km/h]': 'Speed (km/h)',
    'Fuel Rate[L/hr]': 'Fuel rate (L/h)', 'Interval (h)': 'Time since last reading (hours)',
}


def table_choices(case, collected):
    """Friendly label -> (file path, explanation), including true input CSVs."""
    results = ROOT/'outputs/results'
    if case == 'opel':
        choices = {
            '1. Vehicle readings (input)': (Path(collected)/'trip_log.csv', 'Each row records a time, speed and fuel rate. Source-reference columns let us trace the conversion.'),
            '2. Matching refill (input)': (Path(collected)/'refuel.csv', 'This is the matching refill record. Blank odometers and receipt numbers were not supplied by the source.'),
            '3. Fuel estimate vs refill (result)': (results/'fuel_actual_comparison.csv', 'The fuel estimate comes from trapezoids. The refill volume is supplied separately for comparison.'),
            '4. Readings used in the calculation': (results/'own_route_validated_readings.csv', 'Simplified readings used by the calculation. The historical filename does not mean our group collected them.'),
        }
        if Path(collected).resolve() == ROOT/'data/collected':
            choices['5. Corrected vs uncorrected fuel rates'] = (
                results/'opel_rate_model_comparison.csv',
                'Both estimates use the same published refill. Corrections are supplied by the source; we did not tune rates to match the pump.')
        return choices
    if case == 'ved':
        return {
            '1. Readings and individual fuel amounts': (results/'fuel_consumption_data_table.csv', 'Selected observations from VED_180808_week.csv. The last column is each trapezoid’s fuel contribution; the first row has no previous interval.'),
            '2. Fuel and distance (result)': (results/'fuel_consumption_results.csv', 'Totals calculated using all 471 readings from vehicle 119, trip 1025.'),
            '3. What changes with fewer readings?': (results/'trapezoidal_convergence.csv', 'Stride 5 keeps every fifth reading, plus endpoints. Differences are relative to all readings, not a purchase receipt.'),
        }
    return {
        '1. Generated readings': (ROOT/'data/simulated/drive_cycle.csv', 'Artificial readings generated from our declared mathematical model. These were not recorded from a vehicle.'),
        '2. Estimate vs exact answer': (results/'simulated_fuel_validation.csv', 'The exact reference comes from the mathematical formulas, not a pump purchase.'),
        '3. Try shorter sampling intervals': (results/'simulated_convergence.csv', 'This table shows numerical error against the exact model answer as sampling becomes finer.'),
    }
