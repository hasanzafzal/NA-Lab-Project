"""Synthetic inputs test the code; these are NOT measured route/receipt data."""
import copy
import math
from pathlib import Path
import tempfile
import unittest

from fuel_analysis import (composite_trapezoidal, subsample_indices, prepare_route,
                           load_route_comparison, write_route_results, write_csv,
                           LOG_COLUMNS, REFUEL_COLUMNS)


def sample(segment=1, time=0, speed=60, rate=6, economy=""):
    return dict(segment=segment, time_s=time, speed_kmh=speed,
                fuel_rate_lph=rate, fuel_economy_l_per_100km=economy)


def receipt():
    return dict(date="2026-12-13", litres_to_refill=7, odometer_start_km=100,
                odometer_end_km=160, receipt_number="SYNTHETIC-UNIT-TEST")


class IntegrationTests(unittest.TestCase):
    def test_constant_rate(self):
        self.assertEqual(composite_trapezoidal([0, 0.5, 1], [6, 6, 6]), 6)

    def test_nonuniform_linear_function(self):
        self.assertAlmostEqual(composite_trapezoidal([0, .1, .8, 1], [1, 1.2, 2.6, 3]), 2)

    def test_invalid_samples(self):
        for times, values in [([], []), ([0], [1]), ([0, 1], [2]),
                              ([0, 0], [1, 2]), ([1, 0], [1, 2]),
                              ([0, math.nan], [1, 2]), ([0, math.inf], [1, 2]),
                              ([0, 1], [math.nan, 2]), ([0, 1], [1, math.inf]),
                              ([[0], [1]], [1, 2])]:
            with self.subTest(times=times, values=values), self.assertRaises(ValueError):
                composite_trapezoidal(times, values)

    def test_signed_integrals_are_supported(self):
        self.assertEqual(composite_trapezoidal([0, 1], [-2, -2]), -2)

    def test_subsampling_keeps_both_boundaries(self):
        idx = subsample_indices(471, 20)
        self.assertEqual((idx[0], idx[-1], len(idx)), (0, 470, 25))
        self.assertEqual(subsample_indices(3, 100), [0, 2])
        for size, stride in [(1, 1), (3, 0), (3, -1), (3, 1.5)]:
            with self.assertRaises(ValueError):
                subsample_indices(size, stride)


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.log = [sample(time=0), sample(time=3600)]
        self.refuel = [receipt()]

    def test_known_units_and_difference(self):
        result = prepare_route(self.log, self.refuel)
        self.assertEqual(result["estimated_fuel_l"], 6)
        self.assertEqual(result["distance_from_speed_km"], 60)
        self.assertEqual(result["signed_difference_l"], -1)
        self.assertEqual(result["absolute_difference_l"], 1)
        self.assertAlmostEqual(result["relative_difference_percent"], 100/7)
        self.assertEqual(result["distance_difference_percent"], 0)

    def test_engine_off_gaps_are_not_integrated(self):
        log = [sample(1, 0), sample(1, 600), sample(2, 1800), sample(2, 2400)]
        result = prepare_route(log, self.refuel)
        self.assertAlmostEqual(result["estimated_fuel_l"], 2)
        self.assertAlmostEqual(result["distance_from_speed_km"], 20)
        self.assertEqual(result["engine_on_logged_s"], 1200)
        self.assertEqual(result["excluded_engine_off_s"], 1200)

    def test_economy_conversion_while_moving(self):
        log = [sample(time=0, rate="", economy=10), sample(time=3600, rate="", economy=10)]
        self.assertEqual(prepare_route(log, self.refuel)["estimated_fuel_l"], 6)

    def test_direct_rate_has_priority_and_zero_is_retained(self):
        log = [sample(time=0, rate=0, economy=10), sample(time=3600, rate=0, economy=10)]
        self.assertEqual(prepare_route(log, self.refuel)["estimated_fuel_l"], 0)

    def test_idling_requires_direct_rate(self):
        for value in ["", None]:
            log = [sample(time=0, speed=0, rate=value, economy=10), sample(time=3600)]
            with self.assertRaisesRegex(ValueError, "idling"):
                prepare_route(log, self.refuel)
        log = [sample(time=0, speed=0, rate=1.5), sample(time=3600, speed=0, rate=1.5)]
        self.assertEqual(prepare_route(log, self.refuel)["estimated_fuel_l"], 1.5)

    def test_bad_numeric_readings(self):
        for column in ["segment", "time_s", "speed_kmh", "fuel_rate_lph", "fuel_economy_l_per_100km"]:
            for bad in [-1, math.nan, math.inf, "not a number"]:
                log = copy.deepcopy(self.log)
                log[0][column] = bad
                with self.subTest(column=column, bad=bad), self.assertRaises(ValueError):
                    prepare_route(log, self.refuel)

    def test_invalid_timestamps_or_segments(self):
        logs = [
            [sample(time=0), sample(time=0)],
            [sample(time=10), sample(time=0)],
            [sample(1, 0), sample(1, 100), sample(2, 50), sample(2, 200)],
            [sample(1, 0), sample(1, 100), sample(2, 200), sample(2, 300), sample(1, 400)],
            [sample(2, 0), sample(2, 100), sample(1, 200), sample(1, 300)],
            [sample(1, 0), sample(2, 100), sample(2, 200)],
            [sample(1.5, 0), sample(1.5, 100)],
        ]
        for log in logs:
            with self.subTest(log=log), self.assertRaises(ValueError):
                prepare_route(log, self.refuel)

    def test_invalid_refill_records(self):
        for column, bad in [("litres_to_refill", 0), ("litres_to_refill", -1),
                            ("litres_to_refill", math.inf), ("litres_to_refill", math.nan),
                            ("odometer_start_km", -1), ("odometer_end_km", 99),
                            ("odometer_end_km", math.nan), ("receipt_number", ""),
                            ("receipt_number", None), ("date", "13/12/2026")]:
            refill = receipt(); refill[column] = bad
            with self.subTest(column=column, bad=bad), self.assertRaises(ValueError):
                prepare_route(self.log, [refill])
        with self.assertRaises(ValueError):
            prepare_route(self.log, self.refuel * 2)

    def test_empty_and_partial_inputs(self):
        self.assertIsNone(prepare_route([], []))
        for log, refill in [(self.log, []), ([], self.refuel)]:
            with self.assertRaises(ValueError):
                prepare_route(log, refill)

    def test_comparison_overflow_is_rejected(self):
        refill = receipt()
        refill["litres_to_refill"] = 1e-320
        with self.assertRaisesRegex(ValueError, "overflowed"):
            prepare_route(self.log, [refill])

    def test_csv_loading_and_pending_output_cleanup(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            write_csv(folder / "trip_log.csv", self.log, sorted(LOG_COLUMNS))
            write_csv(folder / "refuel.csv", self.refuel, sorted(REFUEL_COLUMNS))
            result = load_route_comparison(folder)
            self.assertEqual(result["estimated_fuel_l"], 6)
            write_route_results(result, folder)
            self.assertTrue((folder / "fuel_actual_comparison.csv").exists())
            self.assertTrue((folder / "own_route_validated_readings.csv").exists())
            write_route_results(None, folder)
            self.assertFalse((folder / "fuel_actual_comparison.csv").exists())
            self.assertFalse((folder / "own_route_validated_readings.csv").exists())
            write_csv(folder / "trip_log.csv", [], sorted(LOG_COLUMNS))
            write_csv(folder / "refuel.csv", [], sorted(REFUEL_COLUMNS))
            self.assertIsNone(load_route_comparison(folder))


if __name__ == "__main__":
    unittest.main()
