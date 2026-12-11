import hashlib
import io
import json
import math
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from solar_sim import balance
from solar_sim.configuracion import cargar_configuracion


CONFIG_ROOT = Path(__file__).resolve().parents[1] / "config"


class MonteCarloTests(unittest.TestCase):
    def trajectory(self, generation=(0.0,), demand=(2.0,)):
        from solar_sim.escenarios import ScenarioDay, Trajectory

        # Datos sintéticos exclusivos de verificación.
        return Trajectory(tuple(
            ScenarioDay(day, "nublado", supplied / 10, supplied, required)
            for day, (supplied, required) in enumerate(zip(generation, demand, strict=True), 1)
        ))

    def parameters(self, *, investment=4.0, penalty=2.0, initial_fraction=1.0,
                   tolerance=0.0):
        from solar_sim.montecarlo import BalanceParameters

        return BalanceParameters(
            initial_charge_fraction=initial_fraction,
            charge_efficiency=1.0,
            discharge_efficiency=0.5,
            outage_tolerance_kwh=tolerance,
            investment_usd_per_kwh=investment,
            penalty_usd_per_kwh=penalty,
        )

    def run_simulation(self, trajectories, grid=(0.0, 1.0), **parameters):
        from solar_sim.montecarlo import run_monte_carlo

        return run_monte_carlo(trajectories, grid, self.parameters(**parameters))

    def stochastic_config(self, seed=17):
        config = cargar_configuracion(CONFIG_ROOT / "prueba" / "balance.json")
        config.update(semilla=seed, replicas=2, g_max=60, c_k=10000, horizonte_dias=6)
        for name, unit in (
            ("semilla", "adimensional"), ("replicas", "adimensional"),
            ("g_max", "kWh"), ("c_k", "USD/kWh"), ("horizonte_dias", "días"),
        ):
            config["procedencia"][name] = {
                "fuente": "Verificación sintética del issue 05",
                "unidad": unit,
                "justificacion": "Trayectorias cortas para verificar la integración.",
                "estado": "vigente",
            }
        return config

    def run_stochastic(self, seed=17, budget=512):
        from solar_sim.montecarlo import run_lcg

        audits = []
        result = run_lcg(
            self.stochastic_config(seed),
            initial_regime="nublado",
            outage_tolerance_kwh=0.0,
            budget_per_replica=budget,
            on_audit=audits.append,
        )
        return result, audits

    def test_tc01_common_trajectory_across_three_capacities(self):
        def fingerprint(generation, demand):
            return hashlib.sha256(repr((generation, demand)).encode("ascii")).hexdigest()

        generation = (5.0, 0.0, 1.0)
        demand = (1.0, 3.0, 2.0)
        observed = []

        def record_balance(supplied, required, **kwargs):
            supplied, required = tuple(supplied), tuple(required)
            observed.append((
                kwargs["capacity_kwh"], kwargs["initial_charge_kwh"],
                fingerprint(supplied, required),
            ))
            return balance.balance_trajectory(supplied, required, **kwargs)

        path = self.trajectory(generation, demand)
        with patch("solar_sim.montecarlo.balance_trajectory", side_effect=record_balance):
            self.run_simulation(iter((path,)), (0.0, 2.0, 4.0), initial_fraction=0.25)

        digest = fingerprint(generation, demand)
        self.assertEqual(observed, [(0.0, 0.0, digest), (2.0, 0.5, digest), (4.0, 1.0, digest)])
        self.assertEqual(
            tuple((day.day, day.regime, day.irradiance) for day in path.days),
            ((1, "nublado", 0.5), (2, "nublado", 0.0), (3, "nublado", 0.1)),
        )
        with self.assertRaisesRegex(ValueError, "consecutivos"):
            type(path)(path.days[1:])

    def test_tc02_capacity_grid_validation_and_preliminary_scale(self):
        from solar_sim.montecarlo import preliminary_grid, validate_capacity_grid

        self.assertEqual(validate_capacity_grid(iter((0, 1, 2.5))), (0, 1, 2.5))
        for invalid in ((), (1, 2), (0, -1), (0, 1, 1), (0, 2, 1),
                        (0, math.inf), (0, math.nan), (0, True)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_capacity_grid(invalid)

        values = dict(
            max_generation_kwh=30,
            cloudy_alpha=2,
            cloudy_beta=4,
            cloudy_end_probability=0.5,
            discharge_efficiency=0.5,
        )
        # G nublada = 10 kWh, déficit = 4 kWh, Kref = 16 kWh.
        self.assertEqual(preliminary_grid(daily_demand_kwh=14, **values),
                         tuple(range(0, 33, 4)))
        # Sin déficit, la escala es Ddet = 8 kWh.
        self.assertEqual(preliminary_grid(daily_demand_kwh=8, **values),
                         tuple(range(0, 17, 2)))
        with self.assertRaises(ValueError):
            preliminary_grid(daily_demand_kwh=0, **values)

    def test_tc03_zero_capacity_has_zero_charge_and_sums_daily_deficits(self):
        from solar_sim.montecarlo import evaluate_trajectory

        path = self.trajectory((5.0, 0.0, 1.0), (1.0, 3.0, 2.0))
        (result,) = evaluate_trajectory(path, (0.0,), self.parameters())
        self.assertEqual([day.end_charge_kwh for day in result.days], [0.0, 0.0, 0.0])
        self.assertEqual([day.unserved_kwh for day in result.days], [0.0, 3.0, 1.0])
        self.assertEqual(result.total_unserved_kwh, 4.0)

    def test_tc04_single_replica_cost_and_daily_outage_tolerance(self):
        path = self.trajectory((0.0, 0.0), (0.75, 0.75))
        results = self.run_simulation((path,), tolerance=0.75).by_capacity
        self.assertEqual([row.outage_probability for row in results], [0.0, 0.0])
        self.assertEqual([row.mean_unserved_kwh for row in results], [1.5, 1.0])
        self.assertEqual(results[1].cost.investment_usd, 4.0)
        self.assertEqual(results[1].cost.penalty_usd, 2.0)
        self.assertEqual(results[1].cost.total_cost_usd, 6.0)

        lower_tolerance = self.run_simulation((path,), tolerance=0.74).by_capacity
        self.assertEqual([row.outage_probability for row in lower_tolerance], [1.0, 1.0])
        self.assertEqual([row.cost for row in lower_tolerance], [row.cost for row in results])

    def test_tc05_multiple_replicas_use_equal_weights_and_reset_charge(self):
        paths = (self.trajectory(demand=(2.0,)), self.trajectory(demand=(0.5,)))
        results = self.run_simulation(iter(paths)).by_capacity
        self.assertEqual([row.replicas for row in results], [2, 2])
        self.assertEqual([row.mean_unserved_kwh for row in results], [1.25, 0.75])
        self.assertEqual([row.outage_probability for row in results], [1.0, 0.5])
        self.assertEqual([row.cost.total_cost_usd for row in results], [2.5, 5.5])
        with self.assertRaisesRegex(ValueError, "réplica"):
            self.run_simulation(iter(()))
        with self.assertRaisesRegex(ValueError, "horizonte"):
            self.run_simulation((*paths, self.trajectory((0.0, 0.0), (2.0, 0.5))))

    def test_tc06_master_seed_reproducibility(self):
        expected, audits = self.run_stochastic(seed=17)
        changed, changed_audits = self.run_stochastic(seed=29)
        self.assertEqual(self.run_stochastic(seed=17), (expected, audits))
        self.assertNotEqual(changed.by_capacity, expected.by_capacity)
        self.assertNotEqual(changed_audits[0].trajectory_sha256, audits[0].trajectory_sha256)

    def test_tc07_standard_error_uses_replicas_and_is_unavailable_for_one(self):
        paths = (
            self.trajectory(demand=(1.0,)),
            self.trajectory(demand=(0.0,)),
            self.trajectory(demand=(0.0,)),
            self.trajectory(demand=(0.0,)),
        )
        no_storage = self.run_simulation(paths).by_capacity[0]
        self.assertEqual(no_storage.outage_probability, 0.25)
        self.assertAlmostEqual(no_storage.outage_standard_error, math.sqrt(0.25 * 0.75 / 4))
        for path in paths[:2]:
            with self.subTest(path=path):
                self.assertIsNone(self.run_simulation((path,)).by_capacity[0].outage_standard_error)

    def test_tc08_minimum_and_ties_prefer_smaller_capacity(self):
        path = self.trajectory((0.0,), (0.5,))
        grid = (0.0, 1.0, 2.0)
        tied = self.run_simulation((path,), grid, investment=1.0)
        self.assertEqual([row.cost.total_cost_usd for row in tied.by_capacity], [1.0, 1.0, 2.0])
        self.assertEqual(tied.minimum.capacity_kwh, 0.0)
        self.assertEqual(self.run_simulation((path,), grid, investment=0.5).minimum.capacity_kwh, 1.0)

    def test_tc09_minimum_on_upper_bound_requires_expansion(self):
        from solar_sim.metricas import UpperGridBoundError

        with self.assertRaisesRegex(UpperGridBoundError, "ampliar la malla"):
            self.run_simulation((self.trajectory(),), (0.0, 1.0, 2.0), investment=0.5)

    def test_tc10_replica_streams_use_separate_segments(self):
        from solar_sim.rng import GeneradorLCG, PresupuestoExcedido

        seed, budget = 17, 512
        _, (first, second) = self.run_stochastic(seed, budget)
        reference = GeneradorLCG(seed)
        reference.uniformes(budget)
        self.assertEqual((first.replica, second.replica), (1, 2))
        self.assertEqual((first.initial_state, second.initial_state), (seed, reference.estado))
        self.assertNotEqual(first.trajectory_sha256, second.trajectory_sha256)
        for audit in (first, second):
            self.assertEqual(audit.budget, budget)
            self.assertGreater(audit.consumed, 0)
            self.assertLessEqual(audit.consumed, audit.budget)
            stream = GeneradorLCG(audit.initial_state)
            stream.uniformes(audit.consumed)
            self.assertEqual(audit.final_state, stream.estado)
        with self.assertRaises(PresupuestoExcedido):
            self.run_stochastic(seed, budget=1)
        with self.assertRaisesRegex(ValueError, "período"):
            self.run_stochastic(seed, budget=GeneradorLCG.M // 2 + 1)

    def test_generated_trajectory_alternates_regimes_and_keeps_daily_fields(self):
        from solar_sim.escenarios import generate_trajectory
        from solar_sim.rng import GeneradorLCG

        config = self.stochastic_config()
        for regime in config["regimenes"].values():
            regime["p"] = 1.0
        stream = GeneradorLCG(config["semilla"], presupuesto=512)
        result = generate_trajectory(config, initial_regime="nublado", uniform=stream.uniforme)
        self.assertEqual([day.day for day in result.days], list(range(1, 7)))
        self.assertEqual(
            [day.regime for day in result.days], ["nublado", "despejado"] * 3,
        )
        for day in result.days:
            self.assertGreater(day.irradiance, 0)
            self.assertLess(day.irradiance, 1)
            self.assertEqual(day.generation_kwh, config["g_max"] * day.irradiance)
            self.assertLessEqual(config["d_min"], day.demand_kwh)
            self.assertLessEqual(day.demand_kwh, config["d_max"])

        config["regimenes"]["nublado"]["p"] = 0.01
        stream = GeneradorLCG(config["semilla"], presupuesto=512)
        longer_cloudy_spells = generate_trajectory(
            config, initial_regime="nublado", uniform=stream.uniforme,
        )
        self.assertEqual([day.regime for day in longer_cloudy_spells.days], ["nublado"] * 6)

    def test_preliminary_grid_uses_verified_inputs_and_leaves_malla_pending(self):
        from solar_sim.configuracion import ConfiguracionPendienteError
        from solar_sim.montecarlo import propose_capacity_grid

        config = self.stochastic_config()
        config.update(tipo="experimento", malla_k="pendiente")
        config["procedencia"]["malla_k"]["estado"] = "pendiente"
        # Verificación sintética: media truncada = 100, media solar nublada = 20.
        grid = propose_capacity_grid(config)
        self.assertEqual(grid, tuple(range(0, 401, 50)))
        self.assertEqual(config["malla_k"], "pendiente")
        config["procedencia"]["mu"]["estado"] = "pendiente"
        with self.assertRaises(ConfiguracionPendienteError) as blocked:
            propose_capacity_grid(config)
        self.assertIn("mu", blocked.exception.faltantes)

    def test_pilot_rejects_pending_configuration_before_sampling(self):
        from solar_sim.montecarlo import main

        errors = io.StringIO()
        with patch("solar_sim.montecarlo.run_lcg") as run, redirect_stderr(errors):
            with self.assertRaises(SystemExit) as blocked:
                main(["--config", str(CONFIG_ROOT / "experimento" / "piloto.json")])
        self.assertEqual(blocked.exception.code, 2)
        self.assertIn("parámetros pendientes", errors.getvalue())
        self.assertIn("semilla", errors.getvalue())
        run.assert_not_called()

    def test_pilot_command_records_audit_and_upper_edge_with_short_synthetic_input(self):
        from solar_sim.montecarlo import main

        config = self.stochastic_config()
        config.update(tipo="experimento", replicas=1, c_k=1)
        with TemporaryDirectory(dir=CONFIG_ROOT.parent) as folder:
            config_path = Path(folder) / "synthetic-test.json"
            report_path = Path(folder) / "audit.json"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            argv = [
                "--config", str(config_path), "--regimen-inicial", "nublado",
                "--tolerancia-apagon-kwh", "0", "--presupuesto-lcg", "512",
                "--salida", str(report_path),
            ]
            message = io.StringIO()
            with patch("solar_sim.montecarlo.PILOT_DAYS", 6), redirect_stderr(message):
                with self.assertRaises(SystemExit) as edge:
                    main(argv)
            self.assertEqual(edge.exception.code, 1)
            self.assertIn("ampliar la malla", message.getvalue())
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["configuracion"], config)
            self.assertGreaterEqual(report["tiempo_segundos"], 0)
            (audit,) = report["auditoria_por_replica"]
            self.assertGreater(audit["consumed"], 0)
            self.assertLessEqual(audit["consumed"], audit["budget"])
            self.assertEqual(audit["budget"], 512)
            self.assertEqual(report["minimo_de_la_malla"]["capacity_kwh"], 100)
            self.assertTrue(report["minimo_de_la_malla"]["upper_edge_requires_expansion"])
            for row in report["metricas_por_capacidad"]:
                self.assertIsNone(row["outage_standard_error"])
                self.assertEqual(row["total_cost_usd"],
                                 row["cost"]["investment_usd"] + row["cost"]["penalty_usd"])

            config.update(c_k=10000)
            config_path.write_text(json.dumps(config), encoding="utf-8")
            with patch("solar_sim.montecarlo.PILOT_DAYS", 6), redirect_stdout(io.StringIO()):
                self.assertEqual(main(argv), 0)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["minimo_de_la_malla"]["capacity_kwh"], 0)
            self.assertFalse(report["minimo_de_la_malla"]["upper_edge_requires_expansion"])


if __name__ == "__main__":
    unittest.main()
