import math
import unittest
from pathlib import Path
from unittest.mock import patch

from solar_sim.configuracion import ConfiguracionPendienteError, ErrorConfiguracion, cargar_configuracion


ROOT = Path(__file__).resolve().parents[1]


class StudyTests(unittest.TestCase):
    def setUp(self):
        self.config = cargar_configuracion(ROOT / "config/prueba/balance.json")

    def test_synthetic_pilot_uses_one_repeatable_7300_day_lcg_replica(self):
        from solar_sim.estudio import run_pilot

        self.config["horizonte_dias"] = 7300
        self.config["replicas"] = 3  # The pilot must still use exactly one.
        result = run_pilot(self.config)
        self.assertEqual((result.generator, result.horizon_days, result.replicas), ("LCG", 7300, 1))
        self.assertEqual(result.seed, self.config["semilla"])
        self.assertTrue(result.reproducible)
        self.assertGreaterEqual(result.uniform_draws, 4 * 7300)
        self.assertGreaterEqual(result.elapsed_seconds, 0)
        self.assertFalse(result.precision_target_met)
        self.assertTrue(all(row.outage_standard_error is None for row in result.stochastic.by_capacity))
        self.assertEqual(
            [row.capacity_kwh for row in result.deterministic],
            [row.capacity_kwh for row in result.stochastic.by_capacity],
        )

    def test_precision_uses_separate_pcg64_flows_and_reports_effective_n(self):
        from solar_sim.estudio import run_precision
        from solar_sim.rng import flujos_pcg64

        self.config.update(horizonte_dias=8, replicas=9)
        with patch("solar_sim.estudio.flujos_pcg64", wraps=flujos_pcg64) as flows:
            result = run_precision(self.config, replica_limit=3)
        self.assertGreaterEqual(flows.call_count, 1)
        for call in flows.call_args_list:
            self.assertEqual(call.args, (self.config["semilla"], 3))
        self.assertEqual((result.generator, result.replicas), ("PCG64", 3))
        self.assertEqual(result.conservative_standard_error, 0.5 / math.sqrt(3))
        self.assertFalse(result.precision_target_met)
        self.assertIsNone(result.uniform_draws)
        for row in result.stochastic.by_capacity:
            self.assertEqual(row.replicas, 3)
            self.assertAlmostEqual(row.outage_standard_error, math.sqrt(row.outage_probability * (1 - row.outage_probability) / 3))
        self.assertEqual([row.capacity_kwh for row in result.deterministic], [row.capacity_kwh for row in result.stochastic.by_capacity])

    def test_strict_worst_case_precision_threshold(self):
        from solar_sim.estudio import MIN_PRECISION_REPLICAS, conservative_standard_error

        self.assertEqual(MIN_PRECISION_REPLICAS, 10_001)
        self.assertEqual(conservative_standard_error(10_000), 0.005)
        self.assertLess(conservative_standard_error(MIN_PRECISION_REPLICAS), 0.005)

    def test_study_does_not_execute_noncompliant_experimental_inputs(self):
        from solar_sim.estudio import run_pilot, run_precision

        pending = cargar_configuracion(ROOT / "config/experimento/piloto.json")
        with self.assertRaises(ConfiguracionPendienteError) as error:
            run_pilot(pending)
        self.assertIn("tolerancia", error.exception.faltantes)
        with self.assertRaisesRegex(ErrorConfiguracion, "7.300"):
            run_pilot(self.config)
        self.config["tipo"] = "experimento"
        with self.assertRaisesRegex(ErrorConfiguracion, "7.300"):
            run_precision(self.config)
        self.config["horizonte_dias"] = 7300
        with self.assertRaisesRegex(ErrorConfiguracion, "cinco capacidades"):
            run_precision(self.config)
