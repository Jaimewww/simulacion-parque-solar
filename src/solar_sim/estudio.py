"""Reproducible LCG pilot and PCG64 precision study on a common capacity grid."""

from dataclasses import asdict, dataclass
from math import floor, isclose, sqrt
from time import perf_counter

from .configuracion import ErrorConfiguracion, validar_para_ejecucion
from .deterministico import deterministic_generation, deterministic_trajectory, mean_irradiance, truncated_normal_mean
from .escenarios import Trajectory, generate_trajectory
from .montecarlo import BalanceParameters, MonteCarloResult, preliminary_grid, run_with_expanding_grid
from .rng import GeneradorLCG, flujos_pcg64


STUDY_HORIZON_DAYS = 7300
PRECISION_THRESHOLD = 0.005
MIN_PRECISION_REPLICAS = floor((0.5 / PRECISION_THRESHOLD) ** 2) + 1


@dataclass(frozen=True, slots=True)
class DeterministicMetrics:
    capacity_kwh: float
    unserved_kwh: float
    cost_usd: float


@dataclass(frozen=True, slots=True)
class StudyResult:
    mode: str
    generator: str
    horizon_days: int
    seed: int
    requested_replicas: int
    stochastic: MonteCarloResult
    deterministic: tuple[DeterministicMetrics, ...]
    elapsed_seconds: float
    uniform_draws: int | None = None
    reproducible: bool | None = None

    @property
    def replicas(self) -> int:
        return self.stochastic.minimum.replicas

    @property
    def conservative_standard_error(self) -> float:
        return conservative_standard_error(self.replicas)

    @property
    def precision_target_met(self) -> bool:
        return self.mode == "precision" and self.conservative_standard_error < PRECISION_THRESHOLD


@dataclass(frozen=True, slots=True)
class _Inputs:
    balance: BalanceParameters
    grid: tuple[float, ...]
    generation: float
    demand: float


def conservative_standard_error(replicas: int) -> float:
    """Worst-case Bernoulli standard error, with the replica as the unit."""
    if isinstance(replicas, bool) or not isinstance(replicas, int) or replicas < 1:
        raise ValueError("El número de réplicas debe ser un entero positivo")
    return 0.5 / sqrt(replicas)


def _prepare(config: dict, *, pilot: bool) -> _Inputs:
    validar_para_ejecucion(config)
    for field in ("semilla", "clima_inicial", "tolerancia"):
        if field not in config:
            raise ErrorConfiguracion(field, "campo obligatorio para ejecutar el estudio")
    experimental = config["tipo"] == "experimento"
    if (pilot or experimental) and config["horizonte_dias"] != STUDY_HORIZON_DAYS:
        raise ErrorConfiguracion("horizonte_dias", "el estudio requiere exactamente 7.300 días por réplica")

    clear, cloudy = (config["regimenes"][regime] for regime in ("despejado", "nublado"))
    demand = truncated_normal_mean(config["mu"], config["sigma"], config["d_min"], config["d_max"])
    irradiance = mean_irradiance(
        clear_alpha=clear["alpha"], clear_beta=clear["beta"], clear_end_probability=clear["p"],
        cloudy_alpha=cloudy["alpha"], cloudy_beta=cloudy["beta"], cloudy_end_probability=cloudy["p"],
    )
    grid = preliminary_grid(
        max_generation_kwh=config["g_max"], daily_demand_kwh=demand,
        cloudy_alpha=cloudy["alpha"], cloudy_beta=cloudy["beta"], cloudy_end_probability=cloudy["p"],
        discharge_efficiency=config["eta_d"],
    )
    registered_grid = config["malla_k"]
    if experimental and (len(registered_grid) != len(grid) or not all(
        isclose(registered, expected, rel_tol=1e-12)
        for registered, expected in zip(registered_grid, grid)
    )):
        raise ErrorConfiguracion("malla_k", f"registre las cinco capacidades iniciales calculadas: {grid}")
    parameters = BalanceParameters(
        initial_charge_fraction=config["s0"], charge_efficiency=config["eta_c"],
        discharge_efficiency=config["eta_d"], outage_tolerance_kwh=config["tolerancia"],
        investment_usd_per_kwh=config["c_k"], penalty_usd_per_kwh=config["c_ens"],
    )
    return _Inputs(parameters, grid, deterministic_generation(config["g_max"], irradiance), demand)


def _compare(inputs: _Inputs, horizon_days: int, stochastic: MonteCarloResult) -> tuple[DeterministicMetrics, ...]:
    rows = []
    arguments = asdict(inputs.balance)
    for stochastic_row in stochastic.by_capacity:
        capacity = stochastic_row.capacity_kwh
        result = deterministic_trajectory(
            inputs.generation, inputs.demand, horizon_days=horizon_days,
            capacity_kwh=capacity, **arguments,
        )
        rows.append(DeterministicMetrics(capacity, result.total_unserved_kwh, result.cost.total_cost_usd))
    return tuple(rows)


def run_pilot(config: dict) -> StudyResult:
    """Audit one LCG replica with replay; replay is not counted as a second replica."""
    started = perf_counter()
    inputs = _prepare(config, pilot=True)
    seed, horizon = config["semilla"], config["horizonte_dias"]

    def make_replica() -> tuple[Trajectory, int]:
        source = GeneradorLCG(seed, presupuesto=GeneradorLCG.M)
        replica = generate_trajectory(config, source.uniforme)
        if len(replica.days) != horizon or any(
            not 0 < day.irradiance < 1 or not config["d_min"] <= day.demand_kwh <= config["d_max"]
            for day in replica.days
        ):
            raise RuntimeError("El piloto produjo una trayectoria fuera de rango")
        return replica, source.consumo

    replica, draws = make_replica()
    if make_replica() != (replica, draws):
        raise RuntimeError("El piloto no se pudo reproducir con la misma semilla")
    stochastic = run_with_expanding_grid(lambda: (replica,), inputs.grid, inputs.balance)
    deterministic = _compare(inputs, horizon, stochastic)
    return StudyResult("pilot", "LCG", horizon, seed, 1, stochastic, deterministic, perf_counter() - started, draws, True)


def run_precision(config: dict, *, replica_limit: int | None = None) -> StudyResult:
    """Run PCG64 replicas. A reduced limit makes a time-limited study reproducible."""
    started = perf_counter()
    inputs = _prepare(config, pilot=False)
    seed, horizon = config["semilla"], config["horizonte_dias"]
    requested = config["replicas"]
    if replica_limit is not None and (
        isinstance(replica_limit, bool) or not isinstance(replica_limit, int) or replica_limit < 1
    ):
        raise ValueError("El límite de réplicas debe ser un entero positivo")
    count = requested if replica_limit is None else min(requested, replica_limit)

    def trajectories():
        for flow in flujos_pcg64(seed, count):
            def uniform() -> float:
                # PCG64 emits in [0, 1); Box–Muller needs the open interval.
                while (sample := flow.random()) == 0.0:
                    pass
                return sample

            yield generate_trajectory(config, uniform)

    stochastic = run_with_expanding_grid(trajectories, inputs.grid, inputs.balance)
    deterministic = _compare(inputs, horizon, stochastic)
    return StudyResult("precision", "PCG64", horizon, seed, requested, stochastic, deterministic, perf_counter() - started)
