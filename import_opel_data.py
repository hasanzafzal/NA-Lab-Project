"""Convert the earliest eligible published Opel refill interval, without inventing fields."""
import argparse
import csv
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import shutil

from fuel_analysis import (ROOT,
                           prepare_route, route_summary_rows, write_csv, write_route_results)

SOURCE_PAGE = 'https://www.kaggle.com/datasets/pedro2025/obd2-panel-opel-2012'
RATE_FIELD = 'REAL_FUEL_USAGE_ML_MIN'
MAX_GAP_S = 5


def value(text):
    try:
        result = float(text)
        return result if math.isfinite(result) and result >= 0 else None
    except (TypeError, ValueError):
        return None


def source_date(text):
    return datetime.strptime(text, '%d-%m-%Y').date()


def audit_intervals(telemetry, refills):
    """Streaming audit. Eligibility never depends on closeness to pump litres."""
    tanks = {}
    with Path(telemetry).open(newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            tank = int(row['segment_id'])
            session = row['segment_file']
            time = datetime.fromisoformat(row['timestamp'])
            base, corrected, speed = (value(row[k]) for k in
                                      ['FUEL_USAGE_ML_MIN', RATE_FIELD, 'SPEED'])
            record = tanks.setdefault(tank, {'rows': 0, 'invalid_rows': 0, 'sessions': {},
                                             'first': time, 'last': time, 'last_session': None,
                                             'last_time': None, 'bad_order': False})
            if record['last_time'] is not None and time <= record['last_time']:
                record['bad_order'] = True
            if record['last_session'] != session and session in record['sessions']:
                record['bad_order'] = True
            record['rows'] += 1
            record['last'] = time
            record['invalid_rows'] += int(any(v is None for v in [base, corrected, speed]))
            part = record['sessions'].setdefault(session, {'rows': 0, 'last': None,
                                                          'corrected_l': 0., 'distance_km': 0.,
                                                          'largest_gap_s': 0.})
            if part['last'] is not None:
                old_time, old_q, old_v = part['last']
                seconds = (time-old_time).total_seconds()
                part['largest_gap_s'] = max(part['largest_gap_s'], seconds)
                if seconds > 0:
                    if corrected is not None and old_q is not None:
                        part['corrected_l'] += seconds * (corrected+old_q) / 120000
                    if speed is not None and old_v is not None:
                        part['distance_km'] += seconds * (speed+old_v) / 7200
            part['rows'] += 1
            part['last'] = (time, corrected, speed)
            record['last_time'], record['last_session'] = time, session
    history = {int(row['Segment_id']): row for row in refills}
    if len(history) != len(refills):
        raise ValueError('Duplicate refill-table IDs.')
    audit = []
    for tank, record in sorted(tanks.items()):
        # Source documentation: dataset_segment_id 25 maps to refueling_segment_id 27.
        # Check this +2 relation against dates, reported distance and published total.
        source_id = tank + 2
        closing, opening = history.get(source_id), history.get(source_id-1)
        reasons = []
        parts = list(record['sessions'].values())
        estimated = math.fsum(p['corrected_l'] for p in parts)
        distance = math.fsum(p['distance_km'] for p in parts)
        largest_gap = max(p['largest_gap_s'] for p in parts)
        if closing is None or opening is None:
            reasons.append('opening or closing refill record missing')
        if record['invalid_rows']:
            reasons.append('missing/nonfinite/negative speed or base/corrected rate')
        if record['bad_order'] or any(p['rows'] < 2 for p in parts):
            reasons.append('unordered/reappearing/short logging sessions')
        if largest_gap > MAX_GAP_S:
            reasons.append('within-session gap exceeds 5 seconds')
        if closing is not None and opening is not None:
            start, end = source_date(opening['Data']), source_date(closing['Data'])
            if not start <= record['first'].date() <= record['last'].date() <= end:
                reasons.append('telemetry dates outside published refill interval')
            # Distance consistency check; the source does not establish an independent odometer origin.
            reported_distance = value(closing['Total_km'])
            if not reported_distance or abs(distance-reported_distance)/reported_distance > .01:
                reasons.append('speed-integrated distance differs from reported distance by over 1%')
            published_integral = value(closing['Trapez_l'])
            if published_integral is None or abs(estimated-published_integral) > .01:
                reasons.append('corrected-rate integral does not reconcile with published Trapez_l')
        audit.append({'dataset_segment_id': tank, 'refueling_segment_id': source_id,
                      'rows': record['rows'], 'sessions': len(parts),
                      'first_timestamp': record['first'].isoformat(sep=' '),
                      'last_timestamp': record['last'].isoformat(sep=' '),
                      'invalid_rows': record['invalid_rows'], 'largest_gap_s': largest_gap,
                      'recomputed_corrected_l': estimated, 'integrated_distance_km': distance,
                      'eligible': not reasons, 'reason': '; '.join(reasons) or 'eligible'})
    return audit, history


def convert_interval(telemetry, dataset_id):
    rows = []
    origin, previous = None, None
    session_number, previous_session = 0, None
    with Path(telemetry).open(newline='', encoding='utf-8-sig') as stream:
        for source_row, row in enumerate(csv.DictReader(stream), 2):
            if int(row['segment_id']) != dataset_id:
                continue
            time = datetime.fromisoformat(row['timestamp'])
            if previous is not None and time <= previous:
                raise ValueError('Selected telemetry is not globally chronological.')
            if origin is None:
                origin = time
            if previous_session != row['segment_file']:
                session_number += 1
                previous_session = row['segment_file']
            raw, corrected, speed = (value(row[k]) for k in
                                      ['FUEL_USAGE_ML_MIN', RATE_FIELD, 'SPEED'])
            if any(v is None for v in [raw, corrected, speed]):
                raise ValueError('Selected interval contains invalid required values.')
            rows.append({'segment': session_number, 'time_s': (time-origin).total_seconds(),
                         'speed_kmh': speed, 'fuel_rate_lph': corrected*.06,
                         'fuel_economy_l_per_100km': '', 'uncorrected_fuel_rate_lph': raw*.06,
                         'source_timestamp': row['timestamp'], 'source_dataset_segment_id': dataset_id,
                         'source_segment_file': row['segment_file'], 'source_csv_row': source_row,
                         'source_corrected_ml_min': row[RATE_FIELD]})
            previous = time
    if not rows:
        raise ValueError('The selected interval has no telemetry.')
    return rows


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def import_data(root=ROOT, raw_folder=None):
    root = Path(root)
    external = root/'data/external/opel_corsa'
    raw = Path(raw_folder) if raw_folder else external/'raw'
    telemetry, history_path = raw/'dataset.csv', raw/'refueling_history.csv'
    with history_path.open(newline='', encoding='utf-8-sig') as stream:
        refills = list(csv.DictReader(stream))
    audit, history = audit_intervals(telemetry, refills)
    eligible = [row for row in audit if row['eligible']]
    if not eligible:
        raise ValueError('No interval passed the declared quality/mapping checks. No CSVs were populated.')
    selected = eligible[0]
    tank, source_id = selected['dataset_segment_id'], selected['refueling_segment_id']
    closing, opening = history[source_id], history[source_id-1]
    rows = convert_interval(telemetry, tank)
    source_reference = f'refueling_history.csv:Lp={closing["Lp"]};Segment_id={source_id}'
    refill = {'date': source_date(closing['Data']).isoformat(), 'litres_to_refill': closing['Refueling'],
              'odometer_start_km': '', 'odometer_end_km': '', 'receipt_number': '',
              'distance_km': closing['Total_km'], 'source_reference': source_reference}
    comparison = prepare_route(rows, [refill], gap_interpretation='unobserved_logging_gaps')
    # Baseline uncorrected MAF estimate is reported too; never adjusted to match the pump.
    baseline_rows = [dict(row, fuel_rate_lph=row['uncorrected_fuel_rate_lph']) for row in rows]
    baseline = prepare_route(baseline_rows, [refill], gap_interpretation='unobserved_logging_gaps')
    collected = root/'data/collected'
    provenance_path = collected/'provenance.json'
    if (collected/'trip_log.csv').exists():
        with (collected/'trip_log.csv').open(newline='') as stream:
            existing = next(csv.DictReader(stream), None)
        if existing and (not provenance_path.exists() or
                         json.loads(provenance_path.read_text()).get('importer') != 'import_opel_data.py'):
            raise ValueError('Collected measurements already exist; refusing to overwrite them.')
    inventory_path = external/'inventory.json'
    inventory = json.loads(inventory_path.read_text()) if inventory_path.exists() else {}
    provenance = {
        'importer': 'import_opel_data.py', 'source_type': 'published_real_obd_and_refill_data',
        'reference_kind': 'published_pump_refill', 'source_page': SOURCE_PAGE,
        'author': 'Pedro Cuisinier (pedro2025)', 'archive_sha256': inventory.get('archive_sha256'),
        'telemetry_sha256': file_hash(telemetry), 'refueling_history_sha256': file_hash(history_path),
        'dataset_segment_id': tank, 'refueling_segment_id': source_id, 'source_reference': source_reference,
        'mapping': 'Source documentation explicitly maps dataset tank 25 to refill ID 27 (+2). Selected mapping additionally checked against refill dates, reported distance and published corrected integral.',
        'selection_rule': 'Earliest dataset interval passing all declared finite/order/session, complete corrected-rate, date, distance and published-integral checks. Not selected by fuel agreement with the pump.',
        'start_refill_date': source_date(opening['Data']).isoformat(),
        'end_refill_date': source_date(closing['Data']).isoformat(),
        'first_logged_timestamp': rows[0]['source_timestamp'], 'last_logged_timestamp': rows[-1]['source_timestamp'],
        'primary_rate_source': RATE_FIELD,
        'rate_definition': 'MAF-based fuel estimate corrected using STFT/LTFT, per source documentation; not a direct fuel-flow measurement.',
        'unit_conversion': 'L/h = source ml/min * 0.06', 'rows_imported': len(rows),
        'rows_dropped_or_interpolated_in_selected_interval': 0,
        'gap_interpretation': 'unobserved_logging_gaps', 'coverage_independently_verified': False,
        'coverage_note': 'Published pump-refill comparison across multiple logged journeys, not a confirmed delivery run. Between-session gaps are unobserved and excluded, not verified engine-off. Distance agreement is a consistency check only: the distance derivation is not independently verified, and complete driving/idling coverage cannot be established.',
        'distance_reference_kind': 'source-reported between-refill distance, not absolute odometer readings',
        'receipt_note': 'Published owner-reported pump litres; receipt images/receipt numbers are not included. source_reference identifies the public record.',
        'published_trapez_l': float(closing['Trapez_l']),
        'published_integral_note': 'Reconciliation check only, not an independent reference. The independent comparison uses Refueling.',
        'percentage_denominator': 'Our percentage difference divides by published pump litres; the source mistake_% uses its own trapezoidal estimate.',
        'uncorrected_maf_estimate_l': baseline['estimated_fuel_l'],
        'uncorrected_relative_difference_percent': baseline['relative_difference_percent'],
    }
    collected.mkdir(parents=True, exist_ok=True)
    external.mkdir(parents=True, exist_ok=True)
    write_csv(collected/'trip_log.csv', rows, list(rows[0]))
    write_csv(collected/'refuel.csv', [refill], list(refill))
    provenance['converted_trip_log_sha256'] = file_hash(collected/'trip_log.csv')
    provenance['converted_refuel_sha256'] = file_hash(collected/'refuel.csv')
    provenance_path.write_text(json.dumps(provenance, indent=2)+'\n')
    write_csv(external/'interval_audit.csv', audit, list(audit[0]))
    shutil.copy2(history_path, external/'refueling_history.csv')
    comparison['provenance'] = provenance
    write_route_results(comparison, root/'outputs/results')
    variants = [{'rate_model': 'Uncorrected MAF estimate', 'estimated_l': baseline['estimated_fuel_l'],
                 'published_pump_l': comparison['actual_fuel_purchased_l'],
                 'relative_difference_percent': baseline['relative_difference_percent']},
                {'rate_model': 'STFT/LTFT-corrected MAF estimate (primary)', 'estimated_l': comparison['estimated_fuel_l'],
                 'published_pump_l': comparison['actual_fuel_purchased_l'],
                 'relative_difference_percent': comparison['relative_difference_percent']}]
    write_csv(root/'outputs/results/opel_rate_model_comparison.csv', variants, list(variants[0]))
    if inventory:
        inventory['status'] = 'DOWNLOADED_SELECTED_INTERVAL_VALIDATED'
        inventory['conversion_status'] = f'Selected telemetry tank {tank}, refill ID {source_id}; see data/collected/provenance.json. Continuous physical coverage is not independently verified.'
        inventory_path.write_text(json.dumps(inventory, indent=2)+'\n')
    return comparison


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-dir', type=Path)
    args = parser.parse_args()
    try:
        result = import_data(raw_folder=args.raw_dir)
        print(f"Imported {len(result['records'])} readings across {result['segment_count']} logging sessions.")
        for row in route_summary_rows(result):
            print(f"{row['quantity']}: {row['value']:.6f} {row['unit']}")
        print(result['provenance']['coverage_note'])
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f'Import stopped: {error}')
