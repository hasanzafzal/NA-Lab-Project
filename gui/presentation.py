"""Plain-language labels and safe result loading for the desktop views."""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_COLLECTED = (ROOT / 'data/collected').resolve()


def is_default_collected(collected, root=ROOT):
    """Return True when collected points to the bundled public data folder."""
    return Path(collected).resolve() == (Path(root) / 'data/collected').resolve()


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
    state = Path(root) / 'outputs/gui_run.json'
    try:
        if state.exists():
            saved = json.loads(state.read_text(encoding='utf-8'))['collected_dir']
            return Path(saved).resolve() == Path(collected).resolve()
        return is_default_collected(collected, root)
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
    'time_h': 'Elapsed time (hours)',
    'speed_kmh': 'Speed (km/h)', 'rate_lph': 'Fuel rate (L/h)',
    'fuel_rate_lph': 'Fuel rate (L/h)', 'quantity': 'What we measured',
    'value': 'Result', 'unit': 'Unit', 'litres_to_refill': 'Published refill (L)',
    'distance_km': 'Reported distance (km)', 'date': 'Refill date',
    'source_reference': 'Published record reference', 'samples': 'Number of readings',
    'estimate_L': 'Estimated fuel (L)',
    'absolute_difference_L': 'Difference from all readings (L)',
    'relative_difference_percent': 'Difference (%)',
    'Time (h)': 'Elapsed time (hours)', 'Vehicle Speed[km/h]': 'Speed (km/h)',
    'Fuel Rate[L/hr]': 'Fuel rate (L/h)', 'Interval (h)': 'Time since last reading (hours)',
}


def with_elapsed_hours(header, rows):
    """Show the integration time units beside the original seconds, without editing CSVs."""
    if 'time_s' not in header or 'time_h' in header:
        return header, rows
    index = header.index('time_s')
    converted = []
    for row in rows:
        hours = float(row[index]) / 3600
        if not math.isfinite(hours):
            raise ValueError('Elapsed time must be finite.')
        converted.append([*row[:index+1], str(hours), *row[index+1:]])
    return [*header[:index+1], 'time_h', *header[index+1:]], converted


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
        if is_default_collected(collected):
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
    raise ValueError(f'Unknown real-data case: {case}')
