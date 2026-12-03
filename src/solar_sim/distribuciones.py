"""Shared probability functions agreed in Issue #2 comment 7365686805.

All arguments and returns are dimensionless. This neutral module uses only
math and numbers: no RNG, NumPy, configuration, balance or random draws.
Public signatures are standard_normal_pdf(z), standard_normal_cdf(z),
beta_mean(alpha, beta), and beta_pdf(x, alpha, beta).
"""

from math import erf, erfc, exp, fsum, isfinite, isnan, lgamma, log, log1p, pi, sqrt, ulp
from numbers import Real

__all__ = ("standard_normal_pdf", "standard_normal_cdf", "beta_mean", "beta_pdf")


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


def _check_beta_shapes(alpha: float, beta: float) -> None:
    """Require finite dimensionless shapes >1, per the model; return None."""
    for name, value in (("alpha", alpha), ("beta", beta)):
        _check_real(name, value)
        if value <= 1:
            raise ValueError(f"{name} must be greater than 1")


def standard_normal_pdf(z: float) -> float:
    """Return phi(z), dimensionless; real standardized z, including +/-inf.

    NaN, booleans and non-real inputs raise ValueError. Both infinite limits
    return zero; very small densities may underflow to zero.
    """
    _check_real("z", z, allow_infinity=True)
    return exp(-0.5 * z * z) / sqrt(2 * pi)


def standard_normal_cdf(z: float) -> float:
    """Return Phi(z) in [0,1]; dimensionless real z, including +/-inf.

    erfc evaluates the negative tail without subtracting two numbers near 1.
    NaN, booleans and non-real inputs raise ValueError. Infinite limits are
    zero and one; a far positive tail can round to one in floating point.
    """
    _check_real("z", z, allow_infinity=True)
    if z < 0:
        return 0.5 * erfc(-z / sqrt(2))
    return 0.5 * (1 + erf(z / sqrt(2)))


def beta_mean(alpha: float, beta: float) -> float:
    """Return dimensionless alpha/(alpha+beta); finite shapes >1 per model.

    Scaling by the larger shape avoids overflow in the denominator.
    Invalid shapes, including booleans, raise ValueError.
    """
    _check_beta_shapes(alpha, beta)
    scale = max(alpha, beta)
    return (alpha / scale) / (alpha / scale + beta / scale)


def beta_pdf(x: float, alpha: float, beta: float) -> float:
    """Return normalized dimensionless Beta density at finite real x.

    Require finite dimensionless alpha,beta>1, even outside the support.
    Return zero outside (0,1), including endpoints; these shapes have zero
    endpoint density. NaN, infinity, booleans or non-real inputs raise
    ValueError. Use lgamma for normalization and log/log1p for powers.
    Underflowing density may be zero; unrepresentable normalization or
    density raises ValueError rather than returning NaN or infinity. Reject
    extreme shapes when log terms have lost at least one unit of resolution
    in log density; lgamma cancellation does not provide uniform accuracy.
    """
    _check_beta_shapes(alpha, beta)
    _check_real("x", x)
    if not 0 < x < 1:
        return 0.0
    total = alpha + beta
    if not isfinite(total):
        raise ValueError("Beta normalization exceeds floating-point precision")
    try:
        log_terms = (
            lgamma(total), -lgamma(alpha), -lgamma(beta),
            (alpha - 1) * log(x), (beta - 1) * log1p(-x),
        )
        # A log-unit uncertainty can change the density by a factor of e.
        # Do not silently return zero at a narrow, very high Beta mode.
        if fsum(ulp(term) for term in log_terms) >= 1:
            raise ValueError("Beta log density exceeds floating-point precision")
        log_density = fsum(log_terms)
        density = exp(log_density)
    except (OverflowError, ValueError) as error:
        raise ValueError("Beta density cannot be represented at floating-point precision") from error
    if not isfinite(density):
        raise ValueError("Beta density must be finite")
    return density
