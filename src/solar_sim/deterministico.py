"""Deterministic reference, equations (13)-(16) of docs/modelo.md.

Energies and demand parameters are in kWh; horizons are positive integer days.
Probabilities, Beta shapes, irradiance and efficiencies are dimensionless.
Cost rates are in USD/kWh; trajectories reuse solar_sim.balance and return
daily energies (kWh), accumulated ENS (kWh), an outage flag and costs (USD).
No function consumes random numbers. Shared numerical interfaces with Issue
#4 remain subject to the explicit agreement required by Issue #2.
"""

from itertools import repeat
from math import erf, erfc, exp, expm1, fsum, isfinite, isnan, pi, sqrt
from numbers import Real

from . import balance as balance_module


def _check_real(name: str, value: float, *, allow_infinity: bool = False) -> None:
    """Validate a real scalar in its caller's unit; exclude bool and NaN.

    Require finiteness unless allow_infinity (a boolean) is true. Return None.
    """
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a real number")
    try:
        valid = not isnan(value) and (allow_infinity or isfinite(value))
    except OverflowError:
        valid = False
    if not valid:
        raise ValueError(f"{name} must be {'real' if allow_infinity else 'finite'}")


def _check_nonnegative(name: str, value: float) -> None:
    """Validate a finite nonnegative scalar in the caller's unit; return None."""
    _check_real(name, value)
    if value < 0:
        raise ValueError(f"{name} must be nonnegative")


def _check_horizon(horizon_days: int) -> None:
    """Require a positive integer horizon (days), excluding bool; return None."""
    if isinstance(horizon_days, bool) or not isinstance(horizon_days, int) or horizon_days <= 0:
        raise ValueError("horizon_days must be a positive integer number of days")


def _initial_charge(capacity_kwh: float, initial_charge_fraction: float) -> float:
    """Return B0=s0*K (kWh); finite K>=0 (kWh), dimensionless s0 in [0,1]."""
    _check_nonnegative("capacity_kwh", capacity_kwh)
    _check_real("initial_charge_fraction", initial_charge_fraction)
    if not 0 <= initial_charge_fraction <= 1:
        raise ValueError("initial_charge_fraction must be in [0, 1]")
    return capacity_kwh * initial_charge_fraction


def stationary_weights(
    clear_end_probability: float, cloudy_end_probability: float,
) -> tuple[float, float]:
    """Return (clear, cloudy) stationary fractions, both dimensionless.

    Inputs are finite dimensionless probabilities in (0,1]. The algebraic
    form pn/(pd+pn), pd/(pd+pn) avoids overflowing the durations 1/p.
    """
    for name, value in (("clear_end_probability", clear_end_probability),
                        ("cloudy_end_probability", cloudy_end_probability)):
        _check_real(name, value)
        if not 0 < value <= 1:
            raise ValueError(f"{name} must be in (0, 1]")
    total = clear_end_probability + cloudy_end_probability
    return cloudy_end_probability / total, clear_end_probability / total


def beta_mean(alpha: float, beta: float) -> float:
    """Return dimensionless alpha/(alpha+beta); finite shapes >1 per model.

    Scaling by the larger shape avoids overflow in the denominator.
    """
    for name, value in (("alpha", alpha), ("beta", beta)):
        _check_real(name, value)
        if value <= 1:
            raise ValueError(f"{name} must be greater than 1")
    scale = max(alpha, beta)
    return (alpha / scale) / (alpha / scale + beta / scale)


def mean_irradiance(
    *, clear_alpha: float, clear_beta: float, cloudy_alpha: float, cloudy_beta: float,
    clear_end_probability: float, cloudy_end_probability: float,
) -> float:
    """Return stationary mean irradiance in [0,1] (dimensionless).

    All inputs are dimensionless: finite Beta shapes >1, end probabilities
    in (0,1]. Require cloudy mean < clear mean, as specified by the model.
    """
    clear_mean = beta_mean(clear_alpha, clear_beta)
    cloudy_mean = beta_mean(cloudy_alpha, cloudy_beta)
    if cloudy_mean >= clear_mean:
        raise ValueError("cloudy Beta mean must be lower than clear Beta mean")
    clear_weight, cloudy_weight = stationary_weights(clear_end_probability, cloudy_end_probability)
    return fsum((clear_weight * clear_mean, cloudy_weight * cloudy_mean))


def deterministic_generation(max_generation_kwh: float, irradiance: float) -> float:
    """Return daily Gdet (kWh); finite Gmax>=0 (kWh), irradiance in [0,1]."""
    _check_nonnegative("max_generation_kwh", max_generation_kwh)
    _check_real("irradiance", irradiance)
    if not 0 <= irradiance <= 1:
        raise ValueError("irradiance must be in [0, 1]")
    return max_generation_kwh * irradiance


def standard_normal_pdf(z: float) -> float:
    """Return phi(z), dimensionless; real standardized z, including +/-inf."""
    _check_real("z", z, allow_infinity=True)
    return exp(-0.5 * z * z) / sqrt(2 * pi)


def standard_normal_cdf(z: float) -> float:
    """Return Phi(z) in [0,1]; dimensionless real z, including +/-inf.

    erfc evaluates the negative tail without subtracting two numbers near 1.
    """
    _check_real("z", z, allow_infinity=True)
    if z < 0:
        return 0.5 * erfc(-z / sqrt(2))
    return 0.5 * (1 + erf(z / sqrt(2)))


def truncated_normal_mean(
    mean_kwh: float, stddev_kwh: float, lower_kwh: float, upper_kwh: float,
) -> float:
    """Return conditional Normal mean (kWh) for lower <= demand <= upper.

    Inputs are in kWh: finite original mean (any sign), finite stddev>0,
    finite lower>=0 and upper>lower (finite or +inf for a lower-only limit).
    Use mu+sigma*(phi(a)-phi(b))/(Phi(b)-Phi(a)), never a sample average.
    erfc evaluates same-tail probability differences; expm1 evaluates the
    density difference. Raise ValueError if floating-point arithmetic cannot
    resolve a positive truncation probability or an admissible finite mean.
    """
    _check_real("mean_kwh", mean_kwh)
    _check_real("stddev_kwh", stddev_kwh)
    if stddev_kwh <= 0:
        raise ValueError("stddev_kwh must be positive")
    _check_nonnegative("lower_kwh", lower_kwh)
    _check_real("upper_kwh", upper_kwh, allow_infinity=True)
    if upper_kwh <= lower_kwh:
        raise ValueError("upper_kwh must be greater than lower_kwh")
    a = (lower_kwh - mean_kwh) / stddev_kwh
    b = (upper_kwh - mean_kwh) / stddev_kwh
    if not isfinite(a) or not a < b:
        raise ValueError("truncation endpoints exceed floating-point precision")
    if a >= 0:
        probability = 0.5 * (erfc(a / sqrt(2)) - erfc(b / sqrt(2)))
    elif b <= 0:
        probability = 0.5 * (erfc(-b / sqrt(2)) - erfc(-a / sqrt(2)))
    else:
        probability = standard_normal_cdf(b) - standard_normal_cdf(a)
    if probability <= 0:
        raise ValueError("truncation probability is below floating-point precision")
    if abs(a) <= abs(b):
        numerator = standard_normal_pdf(a) * -expm1(-0.5 * (b-a) * (b+a))
    else:
        numerator = standard_normal_pdf(b) * expm1(-0.5 * (a-b) * (a+b))
    result = mean_kwh + stddev_kwh * (numerator / probability)
    if not isfinite(result) or not lower_kwh <= result <= upper_kwh:
        raise ValueError("conditional mean cannot be resolved within floating-point precision")
    return result


def deterministic_trajectory(
    generation_kwh: float, demand_kwh: float, *, horizon_days: int,
    capacity_kwh: float, initial_charge_fraction: float, charge_efficiency: float,
    discharge_efficiency: float, outage_tolerance_kwh: float,
    investment_usd_per_kwh: float, penalty_usd_per_kwh: float,
) -> balance_module.TrajectoryBalance:
    """Return the shared balance for constant daily Gdet and Ddet (kWh).

    Require positive integer horizon_days; finite Gdet,Ddet,K>=0 (kWh),
    s0 in [0,1], efficiencies in (0,1] (dimensionless), finite outage tolerance
    >=0 (kWh) and finite rates >=0 (USD/kWh). B0=s0*K is reset on each call.
    Delegate physical and economic validation to balance_trajectory. Return
    daily energies and total ENS (kWh), outage (bool), investment and penalty
    (USD). No random number source or generator budget is used.
    """
    _check_horizon(horizon_days)
    _check_nonnegative("generation_kwh", generation_kwh)
    _check_nonnegative("demand_kwh", demand_kwh)
    initial = _initial_charge(capacity_kwh, initial_charge_fraction)
    _check_real("charge_efficiency", charge_efficiency)
    _check_real("discharge_efficiency", discharge_efficiency)
    return balance_module.balance_trajectory(
        repeat(generation_kwh, horizon_days), repeat(demand_kwh, horizon_days),
        capacity_kwh=capacity_kwh, initial_charge_kwh=initial,
        charge_efficiency=charge_efficiency, discharge_efficiency=discharge_efficiency,
        outage_tolerance_kwh=outage_tolerance_kwh,
        investment_usd_per_kwh=investment_usd_per_kwh,
        penalty_usd_per_kwh=penalty_usd_per_kwh,
    )


def analytical_unserved_energy(
    generation_kwh: float, demand_kwh: float, *, horizon_days: int,
    capacity_kwh: float, initial_charge_fraction: float, discharge_efficiency: float,
) -> float:
    """Return Edet=max[T*(Ddet-Gdet)-eta_d*s0*K,0] in kWh.

    Require positive integer T (days); finite Gdet,Ddet,K>=0 (kWh), finite
    dimensionless s0 in [0,1] and eta_d in (0,1]. Applies only to constant
    generation and demand, including equilibrium and surplus. Reject an
    unrepresentable accumulated deficit. Charging efficiency is absent
    because a constant deficit cannot recharge the battery.
    """
    _check_horizon(horizon_days)
    _check_nonnegative("generation_kwh", generation_kwh)
    _check_nonnegative("demand_kwh", demand_kwh)
    initial = _initial_charge(capacity_kwh, initial_charge_fraction)
    _check_real("discharge_efficiency", discharge_efficiency)
    if not 0 < discharge_efficiency <= 1:
        raise ValueError("discharge_efficiency must be in (0, 1]")
    if generation_kwh >= demand_kwh:
        return 0.0
    result = horizon_days * (demand_kwh - generation_kwh) - discharge_efficiency * initial
    if not isfinite(result):
        raise ValueError("analytical accumulated ENS must be finite (kWh)")
    return max(result, 0.0)
