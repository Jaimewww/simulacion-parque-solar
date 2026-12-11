"""Muestreadores con fuente uniforme inyectable y arnes de diagnostico.

Todos los muestreadores reciben la fuente uniforme de forma *explicita* (un
callable sin argumentos que devuelve el siguiente U en (0, 1)), nunca una fuente
global. Esto los hace verificables con casos deterministicos y medibles
estadisticamente.

Contenido (issue 04):
- Transformada inversa para la duracion de una racha climatica.
- Beta por aceptacion-rechazo con la cota en la moda.
- Normal truncada por rechazo de propuestas Box-Muller.
- Arnes de diagnostico de calidad de una fuente uniforme.

Referencias: `docs/modelo.md`, seccion «Muestreo y generadores».
"""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Tuple

from .distribuciones import beta_pdf

Fuente = Callable[[], float]


# --------------------------------------------------------------------------
# Transformada inversa: duracion de racha  L = 1 + floor(ln(1-U)/ln(1-p))
# --------------------------------------------------------------------------
def longitud_racha(p: float, u: float) -> int:
    """Duracion de racha por transformada inversa a partir de un uniforme `u`.

    Con `p == 1` la racha dura un dia (la formula no esta definida porque
    ln(1-p) -> -inf; se devuelve 1 por convencion del modelo).
    """
    if not 0.0 < p <= 1.0:
        raise ValueError("p debe cumplir 0 < p <= 1")
    if p == 1.0:
        return 1
    if not 0.0 <= u < 1.0:
        raise ValueError("u debe estar en [0, 1)")
    log_u = -math.log1p(-u)
    log_p = -math.log1p(-p)
    cociente = log_u / log_p
    if math.isfinite(cociente):
        return 1 + math.floor(cociente)

    # Para p subnormal, el cociente puede desbordar un float, pero no un int.
    num_u, den_u = log_u.as_integer_ratio()
    num_p, den_p = log_p.as_integer_ratio()
    return 1 + (num_u * den_p) // (den_u * num_p)


def muestrear_racha(p: float, fuente: Fuente) -> int:
    """Extrae un uniforme de `fuente` y devuelve la duracion de la racha.

    Consume exactamente una uniforme cuando 0 < p < 1 y ninguna cuando p == 1.
    """
    if p == 1.0:
        return 1
    return longitud_racha(p, fuente())


# --------------------------------------------------------------------------
# Beta por aceptacion-rechazo
# --------------------------------------------------------------------------
def densidad_beta(x: float, alpha: float, beta: float) -> float:
    """Densidad Beta(alpha, beta) en x (adimensional).

    Adaptador de `solar_sim.distribuciones.beta_pdf`, la fuente numerica comun
    acordada con el issue 02. Requiere alpha, beta finitos y > 1 (`ValueError`
    en otro caso) y devuelve 0 fuera de (0, 1).
    """
    return beta_pdf(x, alpha, beta)


def moda_beta(alpha: float, beta: float) -> float:
    """Moda de la Beta, (alpha-1)/(alpha+beta-2); requiere alpha, beta > 1."""
    if alpha <= 1 or beta <= 1:
        raise ValueError("la cota en la moda requiere alpha > 1 y beta > 1")
    return (alpha - 1) / (alpha + beta - 2)


def cota_beta(alpha: float, beta: float) -> float:
    """Cota M = fBeta(moda): valor maximo de la densidad."""
    return densidad_beta(moda_beta(alpha, beta), alpha, beta)


def acepta_beta(x: float, v: float, alpha: float, beta: float) -> bool:
    """Decision de aceptacion-rechazo: True si V <= fBeta(x)/M."""
    m = cota_beta(alpha, beta)
    return v <= densidad_beta(x, alpha, beta) / m


def muestrear_beta(alpha: float, beta: float, fuente: Fuente) -> float:
    """Un valor Beta por aceptacion-rechazo usando pares (x, V) de `fuente`."""
    valor, _ = _muestrear_beta_con_intentos(alpha, beta, fuente)
    return valor


def _muestrear_beta_con_intentos(
    alpha: float, beta: float, fuente: Fuente
) -> Tuple[float, int]:
    m = cota_beta(alpha, beta)
    intentos = 0
    while True:
        intentos += 1
        x = fuente()
        v = fuente()
        if v <= densidad_beta(x, alpha, beta) / m:
            return x, intentos


def muestrear_beta_muchos(
    n: int, alpha: float, beta: float, fuente: Fuente
) -> Tuple[List[float], float]:
    """`n` valores Beta y la tasa de aceptacion observada (aceptados/intentos)."""
    valores: List[float] = []
    intentos_totales = 0
    for _ in range(n):
        x, intentos = _muestrear_beta_con_intentos(alpha, beta, fuente)
        valores.append(x)
        intentos_totales += intentos
    tasa = n / intentos_totales if intentos_totales else 0.0
    return valores, tasa


# --------------------------------------------------------------------------
# Normal truncada por rechazo de propuestas Box-Muller
# --------------------------------------------------------------------------
def propuesta_box_muller(fuente: Fuente, mu: float, sigma: float) -> float:
    """Una propuesta Normal(mu, sigma^2) via Box-Muller (consume dos uniformes)."""
    u1 = fuente()
    u2 = fuente()
    z = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)
    return mu + sigma * z


def muestrear_normal_truncada_propuestas(
    dmin: float, dmax: float, propuestas: Fuente
) -> Tuple[float, int]:
    """Acepta la primera propuesta que cae en [dmin, dmax].

    `propuestas` es un callable que entrega candidatos Normal ya construidos.
    Devuelve (valor_aceptado, intentos).
    """
    if not dmin < dmax:
        raise ValueError("se requiere dmin < dmax")
    intentos = 0
    while True:
        intentos += 1
        d = propuestas()
        if dmin <= d <= dmax:
            return d, intentos


def muestrear_normal_truncada_muchos(
    n: int,
    mu: float,
    sigma: float,
    dmin: float,
    dmax: float,
    fuente: Fuente,
) -> Tuple[List[float], float]:
    """`n` valores Normal truncada en [dmin, dmax] y la tasa de aceptacion.

    Usa propuestas Box-Muller construidas desde la fuente uniforme.
    """
    if sigma <= 0:
        raise ValueError("sigma debe ser > 0")
    if not dmin < dmax:
        raise ValueError("se requiere dmin < dmax")

    def propuestas() -> float:
        return propuesta_box_muller(fuente, mu, sigma)

    valores: List[float] = []
    intentos_totales = 0
    for _ in range(n):
        d, intentos = muestrear_normal_truncada_propuestas(dmin, dmax, propuestas)
        valores.append(d)
        intentos_totales += intentos
    tasa = n / intentos_totales if intentos_totales else 0.0
    return valores, tasa


# --------------------------------------------------------------------------
# Arnes de diagnostico de calidad de una fuente uniforme
# --------------------------------------------------------------------------
def diagnostico_uniforme(valores: List[float], bins: int = 10) -> Dict[str, object]:
    """Cuatro medidas de calidad de una muestra uniforme en (0, 1).

    Devuelve media, chi-cuadrado de uniformidad (con sus grados de libertad e
    histograma), correlacion de pares sucesivos y autocorrelacion de rezago 1.
    """
    n = len(valores)
    if n < 2:
        raise ValueError("se requieren al menos dos valores")
    if bins < 1:
        raise ValueError("bins debe ser >= 1")

    media = sum(valores) / n

    # Histograma y chi-cuadrado de uniformidad.
    histograma = [0] * bins
    for u in valores:
        idx = int(u * bins)
        if idx == bins:  # borde superior u == 1,0
            idx = bins - 1
        histograma[idx] += 1
    esperado = n / bins
    chi2 = sum((obs - esperado) ** 2 / esperado for obs in histograma)
    gl = bins - 1

    # Varianza muestral (poblacional) para normalizar las correlaciones.
    var = sum((u - media) ** 2 for u in valores) / n

    # Autocorrelacion de rezago 1.
    if var == 0:
        autocorr = 0.0
        corr_pares = 0.0
    else:
        cov = sum(
            (valores[i] - media) * (valores[i + 1] - media) for i in range(n - 1)
        ) / (n - 1)
        autocorr = cov / var

        # Correlacion de Pearson de los pares sucesivos (dispersion U_i vs U_{i+1}).
        xs = valores[:-1]
        ys = valores[1:]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        sxx = sum((x - mx) ** 2 for x in xs)
        syy = sum((y - my) ** 2 for y in ys)
        corr_pares = sxy / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else 0.0

    return {
        "n": n,
        "bins": bins,
        "media": media,
        "varianza": var,
        "chi2": chi2,
        "gl": gl,
        "histograma": histograma,
        "correlacion_pares": corr_pares,
        "autocorrelacion_lag1": autocorr,
    }
