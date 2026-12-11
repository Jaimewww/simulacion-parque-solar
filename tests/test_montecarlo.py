import hashlib
import math
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from solar_sim import balance


HAS_ISSUE_04 = all(
    find_spec(f"solar_sim.{module}") is not None for module in ("rng", "muestreo")
)
ISSUE_04_PENDING = "Requiere solar_sim.rng y solar_sim.muestreo del issue 04"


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
                         (0, 8, 16, 24, 32))
        # Sin déficit, la escala es Ddet = 8 kWh.
        self.assertEqual(preliminary_grid(daily_demand_kwh=8, **values),
                         (0, 4, 8, 12, 16))
        with self.assertRaises(ValueError):
            preliminary_grid(daily_demand_kwh=0, **values)

    def test_generates_alternating_spells_from_one_injected_uniform_source(self):
        from solar_sim.configuracion import cargar_configuracion
        from solar_sim.escenarios import generate_trajectory

        config = cargar_configuracion(Path(__file__).resolve().parents[1] / "config/prueba/balance.json")
        config.update(horizonte_dias=4, clima_inicial="despejado")
        config["regimenes"]["despejado"]["p"] = 0.5
        config["regimenes"]["nublado"]["p"] = 1.0
        sunny_day = (0.75, 0.1, 0.5, 0.25)
        cloudy_day = (0.25, 0.1, 0.5, 0.25)
        draws = iter((0.65, *sunny_day, *sunny_day, *cloudy_day, 0.1, *sunny_day))
        days = generate_trajectory(config, draws.__next__).days
        self.assertEqual([day.day for day in days], [1, 2, 3, 4])
        self.assertEqual([day.regime for day in days], ["despejado", "despejado", "nublado", "despejado"])
        self.assertEqual([day.irradiance for day in days], [0.75, 0.75, 0.25, 0.75])
        self.assertEqual([day.generation_kwh for day in days], [150, 150, 50, 150])
        self.assertEqual([day.demand_kwh for day in days], [100, 100, 100, 100])
        self.assertIsNone(next(draws, None))

    def test_upper_edge_expands_without_changing_the_replica_trajectories(self):
        from solar_sim.metricas import UpperGridBoundError
        from solar_sim.montecarlo import run_with_expanding_grid

        path = self.trajectory()
        runs = []

        def replicas():
            runs.append(path)
            return iter((path,))

        initial = (0, 1, 2)
        parameters = self.parameters(investment=0.5)
        result = run_with_expanding_grid(replicas, initial, parameters, max_expansions=2)
        self.assertEqual(tuple(row.capacity_kwh for row in result.by_capacity), (0, 1, 2, 4, 8))
        self.assertEqual(result.minimum.capacity_kwh, 4)
        self.assertEqual(result.minimum.replicas, 1)
        self.assertEqual(runs, [path, path, path])
        with self.assertRaises(UpperGridBoundError) as error:
            run_with_expanding_grid(replicas, initial, parameters, max_expansions=1)
        self.assertEqual(error.exception.capacity_kwh, 4)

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

    @unittest.skipUnless(HAS_ISSUE_04, ISSUE_04_PENDING)
    def test_tc06_master_seed_reproducibility(self):
        from solar_sim.escenarios import ScenarioDay, Trajectory
        from solar_sim.muestreo import muestrear_beta
        from solar_sim.rng import asignar_tramos

        def run(seed):
            # Usa los muestreadores reales del issue 04 en una verificación de un día.
            samples = (
                muestrear_beta(2, 2, stream.uniforme)
                for stream in asignar_tramos(seed, n_replicas=2, presupuesto=64)
            )
            paths = (Trajectory((ScenarioDay(1, "nublado", x, x, 2.0),)) for x in samples)
            return self.run_simulation(paths)

        expected = run(17)
        self.assertEqual(run(17), expected)
        self.assertNotEqual(run(29).by_capacity, expected.by_capacity)

    def test_deficit_day_fraction_is_distinct_from_replica_outage_probability(self):
        paths = (
            self.trajectory((0, 0, 0, 0), (0, 1, 2, 3)),
            self.trajectory((0, 0, 0, 0), (0, 0, 0, 2)),
        )
        row = self.run_simulation(paths, tolerance=1).by_capacity[0]
        # At K=0, only 2/4 and 1/4 days exceed 1 kWh; both replicas have an outage.
        self.assertEqual(row.outage_probability, 1.0)
        self.assertEqual(row.deficit_day_fraction, 0.375)
        self.assertAlmostEqual(row.deficit_day_fraction_standard_error, 0.125)
        self.assertEqual(row.mean_unserved_kwh, 4.0)
        self.assertEqual(row.cost.total_cost_usd, 8.0)
        strict = self.run_simulation(paths, tolerance=3).by_capacity[0]
        self.assertEqual((strict.outage_probability, strict.deficit_day_fraction), (0.0, 0.0))
        self.assertEqual(strict.mean_unserved_kwh, row.mean_unserved_kwh)
        self.assertEqual(strict.cost, row.cost)
        pilot = self.run_simulation(paths[:1], tolerance=1).by_capacity[0]
        self.assertEqual(pilot.deficit_day_fraction, 0.5)
        self.assertIsNone(pilot.deficit_day_fraction_standard_error)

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

    @unittest.skipUnless(HAS_ISSUE_04, ISSUE_04_PENDING)
    def test_tc10_replica_streams_use_separate_segments(self):
        from solar_sim.rng import GeneradorLCG, PresupuestoExcedido, asignar_tramos

        seed, budget = 17, 8
        streams = asignar_tramos(seed, n_replicas=2, presupuesto=budget)
        sequences = [stream.uniformes(budget) for stream in streams]
        self.assertNotEqual(*sequences)
        self.assertTrue(set(sequences[0]).isdisjoint(sequences[1]))
        self.assertEqual(sequences[0] + sequences[1], GeneradorLCG(seed).uniformes(2 * budget))
        for stream in streams:
            self.assertEqual(stream.consumo, stream.presupuesto)
            with self.assertRaises(PresupuestoExcedido):
                stream.uniforme()


if __name__ == "__main__":
    unittest.main()
