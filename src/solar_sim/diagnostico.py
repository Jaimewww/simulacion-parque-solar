"""Diagnóstico completo del LCG frente a PCG64 y consumo por réplica (issue #7).

Complementa el arnés de `rng.ejecutar_diagnostico` (una sola semilla) con:

- Las cuatro medidas de calidad en varias semillas, para el LCG y para PCG64.
- Veredicto χ² de uniformidad contra su valor crítico tabulado.
- Comparación de autocorrelaciones de rezago 1 entre ambos generadores.
- Medición del consumo de uniformes de una réplica completa (piloto) y su
  valor teórico esperado a partir de las tasas de aceptación.

Uso:

    python -m solar_sim.diagnostico

escribe `results/diagnostico/diagnostico_completo.json` (ignorado por Git).
"""

from __future__ import annotations

import json
import math
import os
from typing import Dict, Iterable, List

from . import muestreo, rng
from .distribuciones import standard_normal_cdf

# Valores críticos de la χ² (cola superior), indexados por (gl, alfa).
CHI2_CRITICOS: Dict[tuple, float] = {
    (9, 0.05): 16.918977604620448,
}


def veredicto_chi2(chi2: float, gl: int, alfa: float = 0.05) -> Dict[str, object]:
    """Compara χ² con su valor crítico; rechaza uniformidad si χ² > crítico."""
    try:
        critico = CHI2_CRITICOS[(gl, alfa)]
    except KeyError:
        raise ValueError(
            f"no hay valor crítico tabulado para gl={gl}, alfa={alfa}"
        ) from None
    return {
        "alfa": alfa,
        "gl": gl,
        "critico": critico,
        "rechaza_uniformidad": chi2 > critico,
    }


def _diagnosticar(muestra: List[float], bins: int) -> Dict[str, object]:
    d = muestreo.diagnostico_uniforme(muestra, bins=bins)
    d.pop("histograma", None)
    d["veredicto"] = veredicto_chi2(d["chi2"], d["gl"])
    return d


def diagnostico_multisemilla(
    semillas: Iterable[int], n_muestras: int = 1_000_000, bins: int = 10
) -> Dict[str, object]:
    """Cuatro medidas y veredicto χ² por semilla para el LCG y para PCG64.

    Cada semilla inicia un LCG propio y un flujo PCG64 derivado con
    `rng.flujos_pcg64(semilla, 1)`. Devuelve las entradas por semilla y un
    resumen con los rechazos y la mayor |autocorrelación lag-1| de cada uno.
    """
    semillas = list(semillas)
    if not semillas:
        raise ValueError("se requiere al menos una semilla")

    entradas = []
    for semilla in semillas:
        lcg = rng.GeneradorLCG(semilla=semilla)
        muestra_lcg = lcg.uniformes(n_muestras)
        flujo = rng.flujos_pcg64(semilla, 1)[0]
        muestra_pcg = [float(u) for u in flujo.random(n_muestras)]
        entradas.append(
            {
                "semilla": semilla,
                "lcg": _diagnosticar(muestra_lcg, bins),
                "pcg64": _diagnosticar(muestra_pcg, bins),
            }
        )

    def _max_abs(generador: str) -> float:
        return max(abs(e[generador]["autocorrelacion_lag1"]) for e in entradas)

    def _rechazos(generador: str) -> int:
        return sum(e[generador]["veredicto"]["rechaza_uniformidad"] for e in entradas)

    return {
        "n_muestras": n_muestras,
        "bins": bins,
        "semillas": entradas,
        "resumen": {
            "rechazos_lcg": _rechazos("lcg"),
            "rechazos_pcg64": _rechazos("pcg64"),
            "max_abs_autocorrelacion_lcg": _max_abs("lcg"),
            "max_abs_autocorrelacion_pcg64": _max_abs("pcg64"),
        },
    }


def consumo_replica(
    fuente: muestreo.Fuente,
    dias: int,
    regimenes: Dict[str, Dict[str, float]],
    clima_inicial: str,
    mu: float,
    sigma: float,
    dmin: float,
    dmax: float,
) -> Dict[str, object]:
    """Cuenta las uniformes que consume una réplica de `dias` días.

    Recorre rachas alternadas de los dos regímenes (duración geométrica por
    transformada inversa) y, por día, una irradiancia Beta del régimen y una
    demanda Normal truncada. Es una medición de consumo, no el escenario del
    simulador (issue #5): solo usa los muestreadores del issue #4.
    """
    if clima_inicial not in regimenes:
        raise ValueError(f"clima_inicial desconocido: {clima_inicial!r}")
    orden = [clima_inicial] + [r for r in regimenes if r != clima_inicial]
    if len(orden) != 2:
        raise ValueError("se requieren exactamente dos regímenes")

    contador = {"n": 0}

    def contada() -> float:
        contador["n"] += 1
        return fuente()

    def propuestas() -> float:
        return muestreo.propuesta_box_muller(contada, mu, sigma)

    dia = rachas = intentos_beta = intentos_normal = 0
    indice = 0
    while dia < dias:
        reg = regimenes[orden[indice % 2]]
        largo = muestreo.muestrear_racha(reg["p"], contada)
        rachas += 1
        for _ in range(min(largo, dias - dia)):
            _, ib = muestreo._muestrear_beta_con_intentos(reg["alpha"], reg["beta"], contada)
            _, iN = muestreo.muestrear_normal_truncada_propuestas(dmin, dmax, propuestas)
            intentos_beta += ib
            intentos_normal += iN
            dia += 1
        indice += 1

    return {
        "dias": dias,
        "uniformes": contador["n"],
        "rachas": rachas,
        "intentos_beta": intentos_beta,
        "intentos_normal": intentos_normal,
        "tasa_beta_observada": dias / intentos_beta if intentos_beta else 0.0,
        "tasa_normal_observada": dias / intentos_normal if intentos_normal else 0.0,
    }


def tasa_teorica_beta(alpha: float, beta: float) -> float:
    """Aceptación con envolvente uniforme y cota en la moda: 1/M."""
    return 1.0 / muestreo.cota_beta(alpha, beta)


def tasa_teorica_normal(mu: float, sigma: float, dmin: float, dmax: float) -> float:
    """Probabilidad de que una propuesta Normal caiga en [dmin, dmax].

    Si el intervalo está entero en una cola, la diferencia se calcula con
    `erfc` en esa cola: Φ(b) − Φ(a) redondea a 0 cuando ambas CDF valen 1.
    """
    a = (dmin - mu) / sigma
    b = (dmax - mu) / sigma
    if a > 0:
        return 0.5 * (math.erfc(a / math.sqrt(2)) - math.erfc(b / math.sqrt(2)))
    if b < 0:
        return 0.5 * (math.erfc(-b / math.sqrt(2)) - math.erfc(-a / math.sqrt(2)))
    return standard_normal_cdf(b) - standard_normal_cdf(a)


def uniformes_esperadas_por_dia(
    regimenes: Dict[str, Dict[str, float]],
    mu: float,
    sigma: float,
    dmin: float,
    dmax: float,
) -> float:
    """Uniformes esperadas por día en el régimen estacionario.

    Beta: 2 por intento, ponderado por la fracción de días w_s de cada régimen.
    Normal: 2 por propuesta Box-Muller. Rachas: una uniforme por racha con
    p < 1, y hay 2 rachas por ciclo de duración media Σ 1/p_s.
    """
    ciclo = sum(1.0 / r["p"] for r in regimenes.values())
    beta = sum(
        (1.0 / r["p"]) / ciclo * 2.0 / tasa_teorica_beta(r["alpha"], r["beta"])
        for r in regimenes.values()
    )
    tasa_normal = tasa_teorica_normal(mu, sigma, dmin, dmax)
    if tasa_normal <= 0.0:
        raise ValueError(
            "la probabilidad de aceptación de la Normal truncada es 0 en "
            "precisión doble; el número esperado de propuestas no es finito"
        )
    normal = 2.0 / tasa_normal
    rachas = sum(1 for r in regimenes.values() if r["p"] < 1.0) / ciclo
    return beta + normal + rachas


# Parámetros sintéticos propuestos al equipo (pendientes de aprobación en
# `config/experimento/piloto.json`). Solo se usan para medir el consumo.
REGIMENES_PROPUESTOS = {
    "despejado": {"alpha": 4, "beta": 2, "p": 0.25},
    "nublado": {"alpha": 2, "beta": 4, "p": 0.5},
}
DEMANDA_PROPUESTA = {"mu": 100.0, "sigma": 10.0, "dmin": 80.0, "dmax": 120.0}
SEMILLAS_DIAGNOSTICO = [2024, 20261202, 20261209, 1, 123456789]


def ejecutar(
    directorio: str = "results/diagnostico",
    semillas: Iterable[int] = SEMILLAS_DIAGNOSTICO,
    n_muestras: int = 1_000_000,
    dias: int = 7300,
    replicas_precision: int = 10_001,
) -> Dict[str, object]:
    """Corre el diagnóstico completo y la medición de consumo; escribe JSON."""
    calidad = diagnostico_multisemilla(semillas, n_muestras=n_muestras)

    generador = rng.GeneradorLCG(semilla=20261209)
    consumo = consumo_replica(
        generador.uniforme, dias, REGIMENES_PROPUESTOS, "despejado",
        **DEMANDA_PROPUESTA,
    )
    por_dia = uniformes_esperadas_por_dia(REGIMENES_PROPUESTOS, **DEMANDA_PROPUESTA)
    periodo = generador.periodo
    total = consumo["uniformes"] * replicas_precision

    informe = {
        "calidad": calidad,
        "consumo_piloto": {
            "semilla_lcg": 20261209,
            "parametros": {"regimenes": REGIMENES_PROPUESTOS, **DEMANDA_PROPUESTA},
            "estado_parametros": "sintéticos propuestos, pendientes de aprobación",
            **consumo,
            "consumo_lcg_auditado": generador.consumo,
            "uniformes_por_dia_observadas": consumo["uniformes"] / dias,
            "uniformes_por_dia_teoricas": por_dia,
            "tasa_beta_teorica": tasa_teorica_beta(4, 2),
            "tasa_normal_teorica": tasa_teorica_normal(**DEMANDA_PROPUESTA),
        },
        "presupuesto_precision": {
            "naturaleza": (
                "extrapolación del consumo de una réplica sintética del LCG; "
                "no es un presupuesto garantizado ni una medición de la "
                "corrida PCG64"
            ),
            "replicas": replicas_precision,
            "uniformes_estimadas": total,
            "periodo_lcg": periodo,
            "fraccion_del_periodo": total / periodo,
        },
    }
    os.makedirs(directorio, exist_ok=True)
    ruta = os.path.join(directorio, "diagnostico_completo.json")
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(informe, fh, indent=2, ensure_ascii=False)
    informe["ruta"] = ruta
    return informe


def _imprimir(informe: Dict[str, object]) -> None:  # pragma: no cover
    print("semilla | gen   | media    | chi2    | rechaza | corr_pares | autocorr_lag1")
    for e in informe["calidad"]["semillas"]:
        for g in ("lcg", "pcg64"):
            d = e[g]
            print(
                f"{e['semilla']} | {g:5} | {d['media']:.6f} | {d['chi2']:7.3f} | "
                f"{d['veredicto']['rechaza_uniformidad']} | "
                f"{d['correlacion_pares']:+.6f} | {d['autocorrelacion_lag1']:+.6f}"
            )
    print("resumen:", json.dumps(informe["calidad"]["resumen"]))
    c = {k: v for k, v in informe["consumo_piloto"].items() if k != "parametros"}
    print("consumo piloto:", json.dumps(c, ensure_ascii=False))
    print("presupuesto precisión:", json.dumps(informe["presupuesto_precision"]))
    print("informe:", informe["ruta"])


if __name__ == "__main__":  # pragma: no cover
    _imprimir(ejecutar())
