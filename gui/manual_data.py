"""Isolated what-if calculations; never changes real-data inputs or results."""
import csv
from pathlib import Path

from fuel_analysis import (ROOT, composite_trapezoidal, finite_number,
                           load_route_comparison, write_csv)


def calculate(records):
    if not records:
        raise ValueError('Load a dataset first.')
    result = []
    fuel = distance = 0.0
    previous = None
    seen = set()
    for row in records:
        segment = finite_number(row['segment'], 'Logging session', 1)
        if not segment.is_integer():
            raise ValueError('Logging session must be an integer.')
        time = finite_number(row['time_s'], 'Elapsed seconds', 0)
        speed = finite_number(row['speed_kmh'], 'Speed', 0)
        rate = finite_number(row['rate_lph'], 'Fuel rate', 0)
        if previous and time <= previous['time_s']:
            raise ValueError('Each timestamp must be greater than the previous timestamp.')
        if previous is None or segment != previous['segment']:
            if segment in seen or (previous and segment <= previous['segment']):
                raise ValueError('Logging sessions must stay in increasing order.')
            seen.add(segment)
        interval = contribution = ''
        if previous and segment == previous['segment']:
            interval = (time-previous['time_s'])/3600
            # Same shared integration function as the real-data workflow.
            contribution = composite_trapezoidal(
                [previous['time_s']/3600, time/3600], [previous['rate_lph'], rate])
            distance += composite_trapezoidal(
                [previous['time_s']/3600, time/3600], [previous['speed_kmh'], speed])
            fuel += contribution
        clean = dict(origin=row.get('origin', 'Recorded'), segment=int(segment),
                     time_s=time, time_h=time/3600, speed_kmh=speed, rate_lph=rate,
                     interval_h=interval, contribution_l=contribution, cumulative_fuel_l=fuel)
        result.append(clean)
        previous = clean
    finite_number(fuel, 'Combined fuel total', 0)
    finite_number(distance, 'Combined distance', 0)
    return {'records': result, 'fuel_l': fuel, 'distance_km': distance,
            'count': len(result), 'sessions': len(seen)}


def load_baseline(case, collected=None, root=ROOT):
    root = Path(root)
    if case == 'ved':
        source = root/'data/original/VED_DynamicData/VED_180808_week.csv'
        with source.open(newline='', encoding='utf-8-sig') as stream:
            rows = [r for r in csv.DictReader(stream) if r['VehId']=='119' and r['Trip']=='1025']
        if not rows:
            raise ValueError('The selected VED trip is missing.')
        rows.sort(key=lambda r: finite_number(r['Timestamp(ms)'], 'Timestamp', 0))
        origin = finite_number(rows[0]['Timestamp(ms)'], 'Timestamp', 0)
        records = [dict(segment=1, time_s=(finite_number(r['Timestamp(ms)'], 'Timestamp', 0)-origin)/1000,
                        speed_kmh=r['Vehicle Speed[km/h]'], rate_lph=r['Fuel Rate[L/hr]']) for r in rows]
        refill = None
        protected = [source]
    elif case == 'opel':
        route = load_route_comparison(collected or root/'data/collected')
        if route is None:
            raise ValueError('The comparison input CSVs are empty.')
        records = route['records']
        refill = route['actual_fuel_purchased_l']
        folder = Path(collected or root/'data/collected')
        protected = [folder/'trip_log.csv', folder/'refuel.csv', folder/'provenance.json']
    else:
        raise ValueError('Choose Opel or VED.')
    result = calculate(records)
    result.update(case=case, original_refill_l=refill,
                  protected_paths=[str(p.resolve()) for p in protected])
    return result


def extend(baseline, additions):
    """Each extra row supplies a positive interval after the previous final reading."""
    records = list(baseline['records'])
    for index, entry in enumerate(additions, 1):
        seconds = finite_number(entry['after_s'], f'New reading {index}: time after previous reading', 0)
        if seconds <= 0:
            raise ValueError('Seconds after the previous reading must be greater than zero.')
        speed = finite_number(entry['speed_kmh'], f'New reading {index}: speed', 0)
        rate = finite_number(entry['rate_lph'], f'New reading {index}: fuel rate', 0)
        previous = records[-1]
        records.append(dict(origin='Manual test',
                            segment=previous['segment'] + int(bool(entry.get('new_session', False))),
                            time_s=previous['time_s']+seconds, speed_kmh=speed, rate_lph=rate))
    result = calculate(records)
    result.update(case=baseline['case'], added_count=len(additions),
                  baseline_fuel_l=baseline['fuel_l'],
                  additional_fuel_l=result['fuel_l']-baseline['fuel_l'],
                  original_refill_l=baseline.get('original_refill_l'),
                  protected_paths=baseline.get('protected_paths', []))
    return result


def export_test(result, path):
    path = Path(path).resolve()
    protected_folders = [ROOT/'data', ROOT/'outputs/results', ROOT/'outputs/graphs']
    if (any(path.is_relative_to(folder.resolve()) for folder in protected_folders)
            or str(path) in result.get('protected_paths', [])):
        raise ValueError('Save manual tests in another folder, such as Documents or outputs/manual_tests. Original data and verified outputs are protected.')
    write_csv(path, result['records'], list(result['records'][0]))
