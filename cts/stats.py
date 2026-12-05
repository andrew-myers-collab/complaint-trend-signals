"""Poisson tail and u-chart math. Pure functions."""
import math


def poisson_upper_tail(c, e):
    """Return P(X >= c) for X ~ Poisson(e). Terms use log space and sum in ascending k."""
    if c <= 0:
        return 1.0
    if e <= 0:
        return 0.0
    log_e = math.log(e)
    total = 0.0
    for k in range(c):
        total += math.exp(k * log_e - e - math.lgamma(k + 1))
    return min(1.0, max(0.0, 1.0 - total))


def baseline_rate(pairs):
    """Return u0 = sum(c) / sum(n) for (complaints, units) pairs."""
    c = sum(p[0] for p in pairs)
    n = sum(p[1] for p in pairs)
    return c / n


def sigma(u0, n):
    return math.sqrt(u0 / n)


def ucl(u0, n):
    return u0 + 3 * sigma(u0, n)


def lcl(u0, n):
    return max(0.0, u0 - 3 * sigma(u0, n))


def z_score(c, n, u0):
    """Standardized value of the rate c/n against u0 (u0 must be > 0)."""
    return (c / n - u0) / sigma(u0, n)


def per_1000(rate):
    """Format a rate per unit as a rate per 1000 units, 3 decimals."""
    return f"{rate * 1000:.3f}"
