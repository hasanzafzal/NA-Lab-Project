"""Manual what-if extensions must calculate correctly and protect recorded data."""
import csv
from pathlib import Path
import tempfile
import unittest

from gui.manual_data import calculate, extend, export_test


def baseline():
    result = calculate([
        dict(segment=1, time_s=0, speed_kmh=60, rate_lph=2),
        dict(segment=1, time_s=3600, speed_kmh=60, rate_lph=2),
    ])
    result.update(case='ved', original_refill_l=None)
    return result


class ManualTestTests(unittest.TestCase):
    def test_extra_readings_add_the_bridge_and_following_trapezoids(self):
        original = baseline()
        extra = [
            dict(after_s=1800, speed_kmh=60, rate_lph=4),
            dict(after_s=900, speed_kmh=30, rate_lph=0),
        ]
        result = extend(original, extra)
        # Original 2 L + average(2,4)*0.5 h + average(4,0)*0.25 h.
        self.assertAlmostEqual(result['fuel_l'], 4)
        self.assertAlmostEqual(result['additional_fuel_l'], 2)
        self.assertAlmostEqual(result['distance_km'], 101.25)
        self.assertEqual(result['count'], 4)
        self.assertEqual(original['count'], 2)
        self.assertEqual(original['records'][-1]['time_s'], 3600)
        self.assertEqual(result['records'][-1]['origin'], 'Manual test')

    def test_new_logging_session_does_not_bridge_the_gap(self):
        result = extend(
            baseline(),
            [
                dict(after_s=86400, speed_kmh=0, rate_lph=1, new_session=True),
                dict(after_s=3600, speed_kmh=0, rate_lph=1),
            ],
        )
        self.assertAlmostEqual(result['fuel_l'], 3)
        self.assertEqual(result['records'][2]['contribution_l'], '')
        self.assertEqual(result['sessions'], 2)

    def test_empty_manual_list_restores_the_baseline(self):
        original = baseline()
        result = extend(original, [])
        self.assertEqual(result['fuel_l'], original['fuel_l'])
        self.assertEqual(result['additional_fuel_l'], 0)
        self.assertEqual(result['records'], original['records'])

    def test_invalid_entries_are_rejected_without_changing_original(self):
        original = baseline()
        bad_cases = [
            ('after_s', 0), ('after_s', -1), ('after_s', 'nan'),
            ('speed_kmh', -1), ('rate_lph', -1), ('rate_lph', 'inf'), ('rate_lph', ''),
        ]
        for field, bad in bad_cases:
            entry = dict(after_s=60, speed_kmh=0, rate_lph=1)
            entry[field] = bad
            with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                extend(original, [entry])
        self.assertEqual(original['fuel_l'], 2)

    def test_export_keeps_manual_origin_and_protects_source_files(self):
        with tempfile.TemporaryDirectory() as folder:
            original = baseline()
            source = Path(folder) / 'trip_log.csv'
            source.write_text('ORIGINAL', encoding='utf-8')
            original['protected_paths'] = [str(source.resolve())]
            result = extend(original, [dict(after_s=60, speed_kmh=0, rate_lph=1)])
            with self.assertRaises(ValueError):
                export_test(result, source)
            self.assertEqual(source.read_text(encoding='utf-8'), 'ORIGINAL')
            target = Path(folder) / 'manual_test.csv'
            export_test(result, target)
            with target.open(encoding='utf-8') as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(rows[-1]['origin'], 'Manual test')
            self.assertAlmostEqual(float(rows[-1]['cumulative_fuel_l']), result['fuel_l'])


if __name__ == '__main__':
    unittest.main()
