"""Capacity grids, Monte Carlo evaluation and the LCG pilot entry point."""

import argparse
import json
import sys
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

from .balance import TrajectoryBalance, balance_trajectory
from .configuracion import (
    ConfiguracionPendienteError,
    ErrorConfiguracion,
    cargar_configuracion,
    validar_configuracion,
    validar_para_ejecucion,
)
from .deterministico import deterministic_generation, truncated_normal_mean
from .distribuciones import _check_real, beta_mean
from .escenarios import Regime, Trajectory, generate_trajectory
from .metricas import CapacityAccumulator, CapacityMetrics, UpperGridBoundError, select_minimum
from .rng import GeneradorLCG, PresupuestoExcedido, asignar_tramos


PILOT_DAYS = 7300


@dataclass(frozen=True, slots=True)
class BalanceParameters:
    """Initial fraction, efficiencies, daily outage tolerance and cost rates."""

    initial_charge_fraction: float
    charge_efficiency: float
    discharge_efficiency: float
    outage_tolerance_kwh: float
    investment_usd_per_kwh: float
    penalty_usd_per_kwh: float

    def __post_init__(self) -> None:
        _check_real("initial_charge_fraction", self.initial_charge_fraction)
        if not 0 <= self.initial_charge_fraction <= 1:
            raise ValueError("La fracción inicial de carga debe estar en [0, 1]")


@dataclass(frozen=True, slots=True)
class MonteCarloResult:
    """Estimates in grid order and the selected minimum within the grid."""

    by_capacity: tuple[CapacityMetrics, ...]
    minimum: CapacityMetrics


@dataclass(frozen=True, slots=True)
class LCGAudit:
    """Segment accounting and a fingerprint of the balance inputs for one replica."""

    replica: int
    initial_state: int
    final_state: int
    consumed: int
    budget: int
    trajectory_sha256: str


def validate_capacity_grid(capacities_kwh: Iterable[float]) -> tuple[float, ...]:
    """Require finite, strictly increasing capacities in kWh, starting at zero."""
    grid = tuple(capacities_kwh)
    for capacity in grid:
        _check_real("capacity_kwh", capacity)
    if not grid or grid[0] != 0:
        raise ValueError("La malla debe comenzar en K = 0 kWh")
    if any(previous >= current for previous, current in zip(grid, grid[1:])):
        raise ValueError("Las capacidades de la malla deben ser estrictamente crecientes")
    return grid


def preliminary_grid(
    *,
    max_generation_kwh: float,
    daily_demand_kwh: float,
    cloudy_alpha: float,
    cloudy_beta: float,
    cloudy_end_probability: float,
    discharge_efficiency: float,
) -> tuple[float, ...]:
    """Build nine preliminary capacities from zero to twice the reference scale.

    Use the deterministic mean daily demand Ddet in kWh and the cloudy Beta
    mean. When the reference deficit is zero, use the positive Ddet as scale.
    """
    _check_real("daily_demand_kwh", daily_demand_kwh)
    if daily_demand_kwh <= 0:
        raise ValueError("La demanda media diaria debe ser positiva (kWh)")
    for name, value in (
        ("cloudy_end_probability", cloudy_end_probability),
        ("discharge_efficiency", discharge_efficiency),
    ):
        _check_real(name, value)
        if not 0 < value <= 1:
            raise ValueError(f"{name} debe estar en (0, 1]")

    cloudy_generation = deterministic_generation(
        max_generation_kwh, beta_mean(cloudy_alpha, cloudy_beta)
    )
    deficit = max(daily_demand_kwh - cloudy_generation, 0.0)
    scale = daily_demand_kwh
    if deficit > 0:
        scale = (deficit / cloudy_end_probability) / discharge_efficiency
    return validate_capacity_grid(scale * (index / 4) for index in range(9))


def propose_capacity_grid(configuration: dict) -> tuple[float, ...]:
    """Derive a provisional mesh using the verified inputs, leaving malla_k untouched."""
    validar_configuracion(configuration)
    provenance = configuration["procedencia"]
    required = (
        "g_max", "mu", "sigma", "d_min", "d_max", "eta_d",
        "regimenes.nublado.alpha", "regimenes.nublado.beta", "regimenes.nublado.p",
    )
    for field in required:
        if provenance[field]["estado"] == "descartado":
            raise ErrorConfiguracion(field, "un parámetro descartado no puede definir la malla")
    pending = [field for field in required if provenance[field]["estado"] == "pendiente"]
    if pending:
        raise ConfiguracionPendienteError(pending)

    cloudy = configuration["regimenes"]["nublado"]
    return preliminary_grid(
        max_generation_kwh=configuration["g_max"],
        daily_demand_kwh=truncated_normal_mean(
            configuration["mu"], configuration["sigma"], configuration["d_min"], configuration["d_max"],
        ),
        cloudy_alpha=cloudy["alpha"],
        cloudy_beta=cloudy["beta"],
        cloudy_end_probability=cloudy["p"],
        discharge_efficiency=configuration["eta_d"],
    )


def evaluate_trajectory(
    trajectory: Trajectory,
    capacities_kwh: Iterable[float],
    parameters: BalanceParameters,
) -> Iterator[TrajectoryBalance]:
    """Balance the same generation and demand for each K, resetting B0=s0*K."""
    grid = validate_capacity_grid(capacities_kwh)
    generation, demand = trajectory.balance_inputs()
    for capacity in grid:
        yield balance_trajectory(
            generation,
            demand,
            capacity_kwh=capacity,
            initial_charge_kwh=parameters.initial_charge_fraction * capacity,
            charge_efficiency=parameters.charge_efficiency,
            discharge_efficiency=parameters.discharge_efficiency,
            outage_tolerance_kwh=parameters.outage_tolerance_kwh,
            investment_usd_per_kwh=parameters.investment_usd_per_kwh,
            penalty_usd_per_kwh=parameters.penalty_usd_per_kwh,
        )


def run_monte_carlo(
    trajectories: Iterable[Trajectory],
    capacities_kwh: Iterable[float],
    parameters: BalanceParameters,
) -> MonteCarloResult:
    """Consume prepared replicas in order, aggregating by capacity in one pass."""
    grid = validate_capacity_grid(capacities_kwh)
    accumulators = [CapacityAccumulator() for _ in grid]
    horizon_days = None
    for trajectory in trajectories:
        if horizon_days is None:
            horizon_days = len(trajectory.days)
        elif len(trajectory.days) != horizon_days:
            raise ValueError("Todas las réplicas deben cubrir el mismo horizonte")

        results = evaluate_trajectory(trajectory, grid, parameters)
        for accumulator, result in zip(accumulators, results, strict=True):
            accumulator.add(result)

    if horizon_days is None:
        raise ValueError("Se requiere al menos una réplica")
    by_capacity = tuple(
        accumulator.summarize(
            capacity,
            investment_usd_per_kwh=parameters.investment_usd_per_kwh,
            penalty_usd_per_kwh=parameters.penalty_usd_per_kwh,
        )
        for capacity, accumulator in zip(grid, accumulators, strict=True)
    )
    return MonteCarloResult(by_capacity, select_minimum(by_capacity))


def run_lcg(
    configuration: dict,
    *,
    initial_regime: Regime,
    outage_tolerance_kwh: float,
    budget_per_replica: int,
    on_audit: Callable[[LCGAudit], None] | None = None,
) -> MonteCarloResult:
    """Sample one trajectory per segment and evaluate it over the declared grid."""
    validar_para_ejecucion(configuration)
    if "semilla" not in configuration:
        raise ErrorConfiguracion("semilla", "la ejecución con LCG requiere una semilla maestra")
    if (
        isinstance(budget_per_replica, bool)
        or not isinstance(budget_per_replica, int)
        or budget_per_replica < 1
    ):
        raise ValueError("El presupuesto por réplica debe ser un entero positivo")
    replicas = configuration["replicas"]
    if replicas * budget_per_replica > GeneradorLCG.M:
        raise ValueError("Los tramos asignados excederían el período del LCG")
    _check_real("outage_tolerance_kwh", outage_tolerance_kwh)
    if outage_tolerance_kwh < 0:
        raise ValueError("La tolerancia de apagón debe ser no negativa (kWh)")

    regimes = configuration["regimenes"]
    cloudy, clear = regimes["nublado"], regimes["despejado"]
    if beta_mean(cloudy["alpha"], cloudy["beta"]) >= beta_mean(clear["alpha"], clear["beta"]):
        raise ErrorConfiguracion("regimenes.nublado", "su irradiancia media debe ser menor que la despejada")

    parameters = BalanceParameters(
        initial_charge_fraction=configuration["s0"],
        charge_efficiency=configuration["eta_c"],
        discharge_efficiency=configuration["eta_d"],
        outage_tolerance_kwh=outage_tolerance_kwh,
        investment_usd_per_kwh=configuration["c_k"],
        penalty_usd_per_kwh=configuration["c_ens"],
    )

    def trajectories() -> Iterator[Trajectory]:
        seed = configuration["semilla"]
        streams = (
            [GeneradorLCG(seed, presupuesto=budget_per_replica)]
            if replicas == 1
            else asignar_tramos(seed, replicas, budget_per_replica)
        )
        for index, stream in enumerate(streams, start=1):
            trajectory = generate_trajectory(
                configuration, initial_regime=initial_regime, uniform=stream.uniforme,
            )
            if on_audit is not None:
                digest = sha256(repr(trajectory.balance_inputs()).encode("ascii")).hexdigest()
                on_audit(LCGAudit(
                    replica=index,
                    initial_state=stream.semilla,
                    final_state=stream.estado,
                    consumed=stream.consumo,
                    budget=budget_per_replica,
                    trajectory_sha256=digest,
                ))
            yield trajectory

    return run_monte_carlo(trajectories(), configuration["malla_k"], parameters)


def _write_report(path: Path, report: dict) -> None:
    content = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    output = NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8")
    temporary = Path(output.name)
    try:
        with output:
            output.write(content + "\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Piloto de dimensionamiento de baterías con LCG")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--proponer-malla", action="store_true", help="calcula la malla preliminar y termina")
    parser.add_argument("--regimen-inicial", choices=("despejado", "nublado"))
    parser.add_argument("--tolerancia-apagon-kwh", type=float)
    parser.add_argument("--presupuesto-lcg", type=int)
    parser.add_argument("--salida", type=Path, default=Path("results/piloto/resumen.json"))
    options = parser.parse_args(argv)

    try:
        configuration = cargar_configuracion(options.config)
        if options.proponer_malla:
            print(json.dumps(propose_capacity_grid(configuration)))
            return 0
        validar_para_ejecucion(configuration)
        if configuration["tipo"] != "experimento":
            raise ValueError("El piloto requiere una configuración de tipo experimento")
        if configuration["horizonte_dias"] != PILOT_DAYS or configuration["replicas"] != 1:
            raise ValueError(f"El piloto requiere una réplica de {PILOT_DAYS} días")
        if None in (options.regimen_inicial, options.tolerancia_apagon_kwh, options.presupuesto_lcg):
            raise ValueError("Indique --regimen-inicial, --tolerancia-apagon-kwh y --presupuesto-lcg aprobados")

        audits: list[LCGAudit] = []
        edge_message = None
        started = perf_counter()
        try:
            result = run_lcg(
                configuration,
                initial_regime=options.regimen_inicial,
                outage_tolerance_kwh=options.tolerancia_apagon_kwh,
                budget_per_replica=options.presupuesto_lcg,
                on_audit=audits.append,
            )
        except UpperGridBoundError as edge:
            by_capacity = edge.by_capacity
            minimum_capacity = edge.capacity_kwh
            edge_message = str(edge)
        else:
            by_capacity = result.by_capacity
            minimum_capacity = result.minimum.capacity_kwh
        elapsed = perf_counter() - started

        grid = configuration["malla_k"]
        report = {
            "configuracion": configuration,
            "comando_argv": sys.orig_argv if argv is None else ["-m", "solar_sim.montecarlo", *argv],
            "regimen_inicial": options.regimen_inicial,
            "tolerancia_apagon_kwh": options.tolerancia_apagon_kwh,
            "tiempo_segundos": elapsed,
            "lcg": {"m": GeneradorLCG.M, "a": GeneradorLCG.A, "c": GeneradorLCG.C},
            "auditoria_por_replica": [asdict(audit) for audit in audits],
            "metricas_por_capacidad": [
                {**asdict(row), "total_cost_usd": row.cost.total_cost_usd} for row in by_capacity
            ],
            "minimo_de_la_malla": {
                "capacity_kwh": minimum_capacity,
                "position": grid.index(minimum_capacity) + 1,
                "upper_edge_requires_expansion": edge_message is not None,
            },
        }
        _write_report(options.salida, report)
    except (ValueError, PresupuestoExcedido, OSError) as error:
        parser.error(str(error))

    if edge_message is not None:
        parser.exit(1, f"{edge_message}\nAuditoría guardada en {options.salida}\n")
    print(options.salida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
