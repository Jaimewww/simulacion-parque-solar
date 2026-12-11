"""Estimates per capacity from complete replica balances."""

from dataclasses import dataclass, field
from math import isfinite, sqrt

from .balance import TrajectoryBalance, TrajectoryCost, calculate_cost


@dataclass(frozen=True, slots=True)
class CapacityMetrics:
    """Replica means and costs for one capacity. A single replica has no SE."""

    capacity_kwh: float
    replicas: int
    mean_unserved_kwh: float
    outage_probability: float
    outage_standard_error: float | None
    cost: TrajectoryCost
    deficit_day_fraction: float | None = None
    deficit_day_fraction_standard_error: float | None = None


@dataclass(slots=True)
class CapacityAccumulator:
    """Update replica statistics without retaining daily or replica balances."""

    outage_tolerance_kwh: float = 0.0
    _mean_deficit_day_fraction: float = field(default=0.0, init=False)
    _deficit_day_fraction_m2: float = field(default=0.0, init=False)
    _replicas: int = field(default=0, init=False)
    _mean_unserved_kwh: float = field(default=0.0, init=False)
    _outages: int = field(default=0, init=False)

    def add(self, result: TrajectoryBalance) -> None:
        """Add ENS, outage flag and the fraction of days above the same threshold."""
        self._replicas += 1
        self._mean_unserved_kwh += (
            result.total_unserved_kwh - self._mean_unserved_kwh
        ) / self._replicas
        self._outages += result.outage
        tolerance = self.outage_tolerance_kwh
        fraction = sum(day.unserved_kwh > tolerance for day in result.days) / len(result.days)
        # Welford's recurrence across whole replicas, not individual days.
        delta = fraction - self._mean_deficit_day_fraction
        self._mean_deficit_day_fraction += delta / self._replicas
        self._deficit_day_fraction_m2 += delta * (fraction - self._mean_deficit_day_fraction)

    def summarize(
        self,
        capacity_kwh: float,
        *,
        investment_usd_per_kwh: float,
        penalty_usd_per_kwh: float,
    ) -> CapacityMetrics:
        """Price the mean ENS in USD and compute the Bernoulli standard error."""
        if not self._replicas:
            raise ValueError("Las métricas requieren al menos una réplica")
        probability = self._outages / self._replicas
        standard_error = (
            sqrt(probability * (1 - probability) / self._replicas)
            if self._replicas > 1
            else None
        )
        deficit_error = None
        if self._replicas > 1:
            deficit_error = sqrt(self._deficit_day_fraction_m2 / (self._replicas * (self._replicas - 1)))
        cost = calculate_cost(
            capacity_kwh,
            self._mean_unserved_kwh,
            investment_usd_per_kwh=investment_usd_per_kwh,
            penalty_usd_per_kwh=penalty_usd_per_kwh,
        )
        if not isfinite(cost.total_cost_usd):
            raise ValueError("El costo total esperado debe ser finito (USD)")
        return CapacityMetrics(
            capacity_kwh, self._replicas, self._mean_unserved_kwh, probability,
            standard_error, cost, self._mean_deficit_day_fraction, deficit_error,
        )


class UpperGridBoundError(ValueError):
    """The selected minimum is at the upper edge and the grid needs extending."""

    def __init__(self, capacity_kwh: float, by_capacity: tuple[CapacityMetrics, ...]):
        self.capacity_kwh = capacity_kwh
        self.by_capacity = by_capacity
        super().__init__(
            f"El mínimo está en el límite superior ({capacity_kwh:g} kWh). "
            "Se debe ampliar la malla de capacidades."
        )


def select_minimum(by_capacity: tuple[CapacityMetrics, ...]) -> CapacityMetrics:
    """Minimize total cost in USD, preferring the smaller capacity on ties."""
    minimum = min(by_capacity, key=lambda row: (row.cost.total_cost_usd, row.capacity_kwh))
    if minimum.capacity_kwh == max(row.capacity_kwh for row in by_capacity):
        raise UpperGridBoundError(minimum.capacity_kwh, by_capacity)
    return minimum
