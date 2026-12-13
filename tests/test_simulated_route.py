"""Tests for the expressly simulated case, never a real receipt comparison."""
import json
import math
from pathlib import Path
import tempfile
import unittest

from simulated_route import (DURATION_S, analyse_simulation, estimate,
                             exact_totals, model, sample_cycle)


class SimulationTests(unittest.TestCase):
    def test_independent_analytical_totals(self):
        # Literal reference from integrating the polynomial speed/fuel model by hand.
        fuel, distance = exact_totals()
        self.assertAlmostEqual(fuel, .992, places=12)
        self.assertAlmostEqual(distance, 64/9, places=12)

    def test_stops_still_consume_fuel(self):
        speed, rate, phase = model(270)
        self.assertEqual((speed, rate, phase), (0, .8, 'idle'))
        speed, rate, phase = model(120)
        self.assertEqual(speed, 40)
        self.assertAlmostEqual(rate, 5.2)
        self.assertEqual(phase, 'driving')

    def test_sampling_is_complete_and_deterministic(self):
        rows = sample_cycle()
        self.assertEqual(rows, sample_cycle())
        self.assertEqual(len(rows), 241)
        self.assertEqual((rows[0]['time_s'], rows[-1]['time_s']), (0, DURATION_S))
        self.assertTrue(all(b['time_s'] > a['time_s'] for a,b in zip(rows, rows[1:])))
        for row in rows:
            self.assertTrue(math.isfinite(row['fuel_rate_lph']))
            self.assertGreaterEqual(row['speed_kmh'], 0)
            self.assertGreaterEqual(row['fuel_rate_lph'], .8)

    def test_nonuniform_grid_keeps_phase_boundaries(self):
        times = {r['time_s'] for r in sample_cycle(17)}
        for start in range(0, DURATION_S, 300):
            self.assertTrue({start, start+240, start+300} <= times)
        estimate(sample_cycle(17))

    def test_reference_is_not_recomputed_from_the_trapezoid(self):
        coarse, _ = estimate(sample_cycle(60))
        fine, distance = estimate(sample_cycle(5))
        self.assertNotEqual(coarse, .992)
        self.assertNotEqual(fine, .992)
        self.assertAlmostEqual(fine, .9917839077503428, places=10)
        self.assertLess(abs(fine - .992), abs(coarse - .992))
        self.assertLess(abs(distance - 64/9), .004)

    def test_finer_sampling_reduces_controlled_numerical_error(self):
        errors = [abs(estimate(sample_cycle(step))[0] - .992) for step in [60,30,15,5,1]]
        self.assertTrue(all(b<a for a,b in zip(errors, errors[1:])))
        self.assertLess(errors[-1], 1e-5)

    def test_generated_files_cannot_overwrite_collected_or_ved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'data/collected').mkdir(parents=True)
            (root/'data/original').mkdir(parents=True)
            original = root/'data/original/sentinel.csv'
            collected = root/'data/collected/refuel.csv'
            original.write_text('real VED placeholder')
            collected.write_text('real measured placeholder')
            result = analyse_simulation(root)
            self.assertEqual(original.read_text(), 'real VED placeholder')
            self.assertEqual(collected.read_text(), 'real measured placeholder')
            metadata = json.loads((root/'data/simulated/model.json').read_text())
            self.assertEqual(metadata['dataset_kind'], 'SIMULATED')
            self.assertIn('not a fuel-purchase', metadata['purpose'])
            self.assertFalse((root/'data/simulated/refuel.csv').exists())
            self.assertFalse((root/'outputs/results/fuel_actual_comparison.csv').exists())
            self.assertTrue(all('Simulated' in r['quantity'] for r in result['summary']))
            self.assertTrue(all(r['dataset_kind']=='SIMULATED' for r in result['convergence']))

    def test_invalid_sampling_inputs(self):
        for step in [0,-1,1.5,True]:
            with self.assertRaises(ValueError):sample_cycle(step)
        for time in [-1, DURATION_S+1]:
            with self.assertRaises(ValueError):model(time)


if __name__ == '__main__':
    unittest.main()
