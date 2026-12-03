"""Daily battery balance (energy in kWh and costs in USD)."""

from collections.abc import Iterable
from dataclasses import dataclass
from math import fsum, isfinite


@dataclass(frozen=True, slots=True)
class DayBalance:
    """Surplus, deficit, charged, delivered, final charge and unserved energy (kWh)."""

    surplus_kwh: float
    deficit_kwh: float
    charge_added_kwh: float
    battery_delivered_kwh: float
    end_charge_kwh: float
    unserved_kwh: float


@dataclass(frozen=True, slots=True)
class TrajectoryCost:
    """Investment and penalty for one trajectory, both in USD."""

    investment_usd: float
    penalty_usd: float

    @property
    def total_cost_usd(self) -> float:
        """Return the sum of investment and penalty, in USD."""
        return self.investment_usd + self.penalty_usd


@dataclass(frozen=True, slots=True)
class TrajectoryBalance:
    """Daily results, accumulated ENS (kWh), outage flag and costs (USD)."""

    days: tuple[DayBalance, ...]
    total_unserved_kwh: float
    outage: bool
    cost: TrajectoryCost


def _check_nonnegative(name: str, value: float) -> None:
    if not isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and nonnegative")


def _check_battery(
    capacity_kwh: float,
    charge_kwh: float,
    charge_name: str,
    charge_efficiency: float,
    discharge_efficiency: float,
) -> None:
    _check_nonnegative("capacity_kwh", capacity_kwh)
    if not 0 <= charge_kwh <= capacity_kwh:
        raise ValueError(f"{charge_name} must be between zero and capacity_kwh")
    if not 0 < charge_efficiency <= 1:
        raise ValueError("charge_efficiency must be in (0, 1]")
    if not 0 < discharge_efficiency <= 1:
        raise ValueError("discharge_efficiency must be in (0, 1]")


def _balance_day(
    generation_kwh: float,
    demand_kwh: float,
    previous_charge_kwh: float,
    capacity_kwh: float,
    charge_efficiency: float,
    discharge_efficiency: float,
) -> DayBalance:
    _check_nonnegative("generation_kwh", generation_kwh)
    _check_nonnegative("demand_kwh", demand_kwh)

    net_kwh = generation_kwh - demand_kwh
    surplus = max(net_kwh, 0.0)
    deficit = max(-net_kwh, 0.0)
    charge_added = min(charge_efficiency * surplus, capacity_kwh - previous_charge_kwh)
    deliverable = discharge_efficiency * previous_charge_kwh
    delivered = min(deficit, deliverable)

    # Clamp roundoff at the physical bounds, not ENS used for aggregates and cost.
    end_charge = previous_charge_kwh + charge_added - delivered / discharge_efficiency
    end_charge = min(capacity_kwh, max(0.0, end_charge))
    return DayBalance(surplus, deficit, charge_added, delivered, end_charge, deficit - delivered)


def balance_day(
    generation_kwh: float,
    demand_kwh: float,
    previous_charge_kwh: float,
    *,
    capacity_kwh: float,
    charge_efficiency: float,
    discharge_efficiency: float,
) -> DayBalance:
    """Balance one day and return each energy flow and final charge in kWh.

    Generation, demand, previous charge and capacity are in kWh; efficiencies
    are dimensionless fractions in (0, 1]. Direct supply takes precedence.
    """
    _check_battery(
        capacity_kwh,
        previous_charge_kwh,
        "previous_charge_kwh",
        charge_efficiency,
        discharge_efficiency,
    )
    return _balance_day(
        generation_kwh,
        demand_kwh,
        previous_charge_kwh,
        capacity_kwh,
        charge_efficiency,
        discharge_efficiency,
    )


def sum_unserved_energy(daily_unserved_kwh: Iterable[float]) -> float:
    """Sum daily unserved energy (kWh) and return the trajectory total (kWh)."""
    return fsum(daily_unserved_kwh)


def has_outage(daily_unserved_kwh: Iterable[float], *, tolerance_kwh: float) -> bool:
    """Return whether any day's unserved energy strictly exceeds the tolerance (kWh)."""
    _check_nonnegative("tolerance_kwh", tolerance_kwh)
    return any(ens > tolerance_kwh for ens in daily_unserved_kwh)


def calculate_cost(
    capacity_kwh: float,
    total_unserved_kwh: float,
    *,
    investment_usd_per_kwh: float,
    penalty_usd_per_kwh: float,
) -> TrajectoryCost:
    """Price capacity and accumulated ENS (kWh) using unit rates (USD/kWh).

    Return the fixed investment and trajectory penalty in USD.
    """
    _check_nonnegative("capacity_kwh", capacity_kwh)
    _check_nonnegative("total_unserved_kwh", total_unserved_kwh)
    _check_nonnegative("investment_usd_per_kwh", investment_usd_per_kwh)
    _check_nonnegative("penalty_usd_per_kwh", penalty_usd_per_kwh)
    return TrajectoryCost(
        capacity_kwh * investment_usd_per_kwh,
        total_unserved_kwh * penalty_usd_per_kwh,
    )


def balance_trajectory(
    generation_kwh: Iterable[float],
    demand_kwh: Iterable[float],
    *,
    capacity_kwh: float,
    initial_charge_kwh: float,
    charge_efficiency: float,
    discharge_efficiency: float,
    outage_tolerance_kwh: float,
    investment_usd_per_kwh: float,
    penalty_usd_per_kwh: float,
) -> TrajectoryBalance:
    """Balance equally long daily generation and demand series (kWh).

    Capacity, initial charge and the daily outage tolerance are in kWh.
    Efficiencies are dimensionless; cost rates are in USD/kWh. Return daily
    energy flows (kWh), total ENS (kWh), the outage flag and costs (USD).
    The outage threshold does not change the ENS or cost calculation.
    """
    _check_battery(
        capacity_kwh,
        initial_charge_kwh,
        "initial_charge_kwh",
        charge_efficiency,
        discharge_efficiency,
    )
    days: list[DayBalance] = []
    charge = initial_charge_kwh
    for generation, demand in zip(generation_kwh, demand_kwh, strict=True):
        day = _balance_day(
            generation,
            demand,
            charge,
            capacity_kwh,
            charge_efficiency,
            discharge_efficiency,
        )
        days.append(day)
        charge = day.end_charge_kwh

    total_ens = sum_unserved_energy(day.unserved_kwh for day in days)
    outage = has_outage((day.unserved_kwh for day in days), tolerance_kwh=outage_tolerance_kwh)
    cost = calculate_cost(
        capacity_kwh,
        total_ens,
        investment_usd_per_kwh=investment_usd_per_kwh,
        penalty_usd_per_kwh=penalty_usd_per_kwh,
    )
    return TrajectoryBalance(tuple(days), total_ens, outage, cost)
