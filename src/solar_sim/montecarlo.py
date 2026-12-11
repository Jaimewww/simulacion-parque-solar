"""Capacity grids and Monte Carlo evaluation of prepared daily trajectories."""

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

from .balance import TrajectoryBalance, balance_trajectory
from .deterministico import deterministic_generation
from .distribuciones import _check_real, beta_mean
from .escenarios import Trajectory
from .metricas import CapacityAccumulator, CapacityMetrics, UpperGridBoundError, select_minimum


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
    """Build five preliminary capacities from zero to twice the reference scale.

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
    return validate_capacity_grid(scale * (index / 2) for index in range(5))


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
    accumulators = [CapacityAccumulator(outage_tolerance_kwh=parameters.outage_tolerance_kwh) for _ in grid]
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


def run_with_expanding_grid(
    trajectories: Callable[[], Iterable[Trajectory]],
    capacities_kwh: Iterable[float],
    parameters: BalanceParameters,
    *,
    max_expansions: int = 8,
) -> MonteCarloResult:
    """Double the upper capacity until the minimum is interior or the limit is reached.

    The factory must replay the same replicas in the same order on every call.
    Replaying instead of retaining all trajectories bounds study memory.
    """
    if isinstance(max_expansions, bool) or not isinstance(max_expansions, int) or max_expansions < 0:
        raise ValueError("El máximo de ampliaciones debe ser un entero no negativo")
    grid = validate_capacity_grid(capacities_kwh)
    for attempt in range(max_expansions + 1):
        try:
            return run_monte_carlo(trajectories(), grid, parameters)
        except UpperGridBoundError:
            upper = 2.0 * grid[-1]
            if attempt == max_expansions or not grid[-1] < upper < float("inf"):
                raise
            grid = (*grid, upper)
