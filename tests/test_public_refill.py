"""Synthetic fixtures for public-data conversion; not project measurements."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from fuel_analysis import prepare_route, load_route_comparison, write_csv
from import_opel_data import import_data
from test_fuel_analysis import sample, receipt


class PublishedReferenceTests(unittest.TestCase):
    def test_reported_distance_without_invented_odometer_or_receipt(self):
        ref = dict(date='2026-12-13', litres_to_refill=7, distance_km=60,
                   source_reference='public-test-record')
        result = prepare_route([sample(time=0), sample(time=3600)], [ref])
        self.assertEqual(result['estimated_fuel_l'], 6)
        self.assertIsNone(result['distance_from_odometer_km'])
        self.assertEqual(result['reference_distance_km'], 60)
        self.assertEqual(result['distance_reference_kind'], 'reported_between_refills')

    def test_unobserved_gaps_are_excluded_without_claiming_engine_off(self):
        log = [sample(1, 0), sample(1, 600), sample(2, 1800), sample(2, 2400)]
        result = prepare_route(log, [receipt()], gap_interpretation='unobserved_logging_gaps')
        self.assertAlmostEqual(result['estimated_fuel_l'], 2)
        self.assertEqual(result['excluded_gap_s'], 1200)
        self.assertIsNone(result['excluded_engine_off_s'])

    def test_inconsistent_or_partial_distance_is_rejected(self):
        ref = receipt()
        ref['distance_km'] = 70
        with self.assertRaises(ValueError):
            prepare_route([sample(time=0), sample(time=3600)], [ref])
        del ref['odometer_end_km']
        with self.assertRaises(ValueError):
            prepare_route([sample(time=0), sample(time=3600)], [ref])

    def test_zero_source_distance_is_rejected(self):
        with self.assertRaises(ValueError):
            prepare_route([sample(time=0), sample(time=3600)],
                          [dict(date='2026-12-13', litres_to_refill=7,
                                distance_km=0, source_reference='test')])

    def test_conversion_mapping_units_selection_and_tamper_check(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw = root/'raw'
            # First interval has much worse pump agreement. It must still win.
            history = [dict(Lp=i, Segment_id=i+2, Data=f'0{i+1}-01-2025',
                            Refueling=100 if i == 1 else 1, Total_km=1, Trapez_l=1)
                       for i in range(3)]
            write_csv(raw/'refueling_history.csv', history, list(history[0]))
            rows = [dict(timestamp=f'2025-01-0{tank} 12:00:0{s}', segment_id=tank,
                         segment_file=f'{tank}_01', FUEL_USAGE_ML_MIN=30000,
                         REAL_FUEL_USAGE_ML_MIN=60000, SPEED=3600)
                    for tank in [1, 2] for s in [0, 1]]
            write_csv(raw/'dataset.csv', rows, list(rows[0]))
            result = import_data(root, raw)
            self.assertEqual(result['provenance']['dataset_segment_id'], 1)
            self.assertEqual(result['provenance']['refueling_segment_id'], 3)
            self.assertAlmostEqual(result['estimated_fuel_l'], 1)
            self.assertEqual(result['actual_fuel_purchased_l'], 100)
            converted = root/'data/collected'
            loaded = load_route_comparison(converted)
            self.assertEqual(loaded['reference_distance_km'], 1)
            with (converted/'refuel.csv').open() as stream:
                ref = next(csv.DictReader(stream))
            self.assertEqual(ref['receipt_number'], '')
            self.assertEqual(ref['odometer_start_km'], '')
            with (converted/'trip_log.csv').open('a') as stream:
                stream.write('\n')
            with self.assertRaisesRegex(ValueError, 'changed after import'):
                load_route_comparison(converted)

    def test_crlf_line_endings_pass_provenance_check_while_edits_fail(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw = root / 'raw'
            history = [
                dict(Lp=0, Segment_id=2, Data='01-01-2025', Refueling=1, Total_km=1, Trapez_l=1),
                dict(Lp=1, Segment_id=3, Data='02-01-2025', Refueling=10, Total_km=1, Trapez_l=1),
            ]
            write_csv(raw / 'refueling_history.csv', history, list(history[0]))
            rows = [
                dict(timestamp=f'2025-01-01 12:00:0{s}', segment_id=1, segment_file='1_01',
                     FUEL_USAGE_ML_MIN=30000, REAL_FUEL_USAGE_ML_MIN=60000, SPEED=3600)
                for s in [0, 1]
            ]
            write_csv(raw / 'dataset.csv', rows, list(rows[0]))
            import_data(root, raw)
            converted = root / 'data/collected'
            for name in ['trip_log.csv', 'refuel.csv']:
                path = converted / name
                path.write_bytes(path.read_bytes().replace(b'\n', b'\r\n'))
            loaded = load_route_comparison(converted)
            self.assertAlmostEqual(loaded['estimated_fuel_l'], 1)
            path = converted / 'refuel.csv'
            path.write_bytes(path.read_bytes() + b'\r\n')
            with self.assertRaisesRegex(ValueError, 'changed after import'):
                load_route_comparison(converted)


if __name__ == '__main__':
    unittest.main()
