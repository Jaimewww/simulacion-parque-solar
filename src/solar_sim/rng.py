"""Generador congruencial lineal (LCG), tramos con presupuesto y contraste PCG64.

Este modulo implementa el LCG con las constantes didacticas de `docs/modelo.md`:

    X_{n+1} = (a X_n + c) mod m
    U_n     = (X_n + 0,5) / m
    m = 2**32,  a = 1.664.525,  c = 1.013.904.223

Decisiones de diseno
--------------------
- El estado inicial es la semilla. Cada extraccion *avanza primero* el estado y
  luego entrega el uniforme, de modo que la semilla nunca se emite directamente
  y la secuencia de salidas usa los estados X_1, X_2, ...
- El consumo de la secuencia se audita: cada generador conoce cuantas uniformes
  ha entregado. Si se le asigna un presupuesto (tramo) y se intenta exceder, se
  lanza `PresupuestoExcedido`; no hay truncamiento silencioso.
- Los tramos se asignan por avance de estado sobre una unica secuencia. Tramos
  no solapados no comparten indices de extraccion, pero *no* se declaran
  independientes por ese solo hecho (ver `docs/modelo.md`).

NumPy aparece aqui como generador de contraste (PCG64) y solo se importa cuando
se usan las funciones de contraste.
"""

from __future__ import annotations

from typing import Dict, List


class PresupuestoExcedido(RuntimeError):
    """Una replica intento extraer mas uniformes que su presupuesto (tramo)."""


class GeneradorLCG:
    """Generador congruencial lineal con contabilidad de consumo.

    Parametros
    ----------
    semilla : int
        Estado inicial X_0. Se reduce modulo `M`.
    presupuesto : int | None
        Numero maximo de uniformes que este generador puede entregar. `None`
        significa sin limite (util para diagnostico, no para una replica).
    """

    M: int = 2 ** 32
    A: int = 1_664_525
    C: int = 1_013_904_223

    def __init__(self, semilla: int, presupuesto: int | None = None) -> None:
        if presupuesto is not None and presupuesto < 0:
            raise ValueError("el presupuesto no puede ser negativo")
        self._semilla = int(semilla) % self.M
        self._estado = self._semilla
        self._consumo = 0
        self._presupuesto = presupuesto

    # --- introspeccion -------------------------------------------------
    @property
    def semilla(self) -> int:
        return self._semilla

    @property
    def estado(self) -> int:
        return self._estado

    @property
    def consumo(self) -> int:
        """Uniformes entregadas hasta ahora."""
        return self._consumo

    @property
    def presupuesto(self) -> int | None:
        return self._presupuesto

    @property
    def periodo(self) -> int:
        """Periodo teorico maximo del LCG con estos parametros."""
        return self.M

    def restante(self) -> int | None:
        """Uniformes que aun pueden extraerse dentro del tramo."""
        if self._presupuesto is None:
            return None
        return self._presupuesto - self._consumo

    # --- recurrencia ---------------------------------------------------
    @classmethod
    def avanzar_estado(cls, estado: int) -> int:
        """Aplica la recurrencia X_{n+1} = (a X_n + c) mod m a un estado dado."""
        return (cls.A * (int(estado) % cls.M) + cls.C) % cls.M

    def uniforme(self) -> float:
        """Entrega el siguiente U_n en (0, 1) y contabiliza el consumo."""
        if self._presupuesto is not None and self._consumo >= self._presupuesto:
            raise PresupuestoExcedido(
                f"tramo agotado: presupuesto={self._presupuesto}, "
                f"consumo={self._consumo}"
            )
        self._estado = self.avanzar_estado(self._estado)
        self._consumo += 1
        return (self._estado + 0.5) / self.M

    def uniformes(self, n: int) -> List[float]:
        """Entrega `n` uniformes como lista."""
        return [self.uniforme() for _ in range(n)]


def asignar_tramos(
    semilla: int, n_replicas: int, presupuesto: int
) -> List[GeneradorLCG]:
    """Asigna un tramo por avance de estado a cada replica.

    Cada replica recibe un `GeneradorLCG` con el mismo presupuesto. El estado
    inicial del tramo r+1 es el estado al que llega el tramo r tras consumir su
    presupuesto completo, de modo que los indices de extraccion (los estados
    X emitidos) no se solapan entre tramos.

    Advertencia: la no superposicion de tramos no implica independencia
    estadistica; sigue siendo una unica secuencia del mismo LCG.
    """
    if n_replicas < 0:
        raise ValueError("n_replicas no puede ser negativo")
    if presupuesto < 0:
        raise ValueError("presupuesto no puede ser negativo")

    tramos: List[GeneradorLCG] = []
    estado = int(semilla) % GeneradorLCG.M
    for _ in range(n_replicas):
        tramos.append(GeneradorLCG(estado, presupuesto=presupuesto))
        # Avanzar el estado `presupuesto` veces: ese es el estado donde empieza
        # el siguiente tramo, justo despues del ultimo indice emitido por este.
        for _ in range(presupuesto):
            estado = GeneradorLCG.avanzar_estado(estado)
    return tramos


# --------------------------------------------------------------------------
# Contraste con PCG64 (NumPy). Se importa NumPy solo al usar estas funciones.
# --------------------------------------------------------------------------
def flujos_pcg64(semilla: int, n_replicas: int):
    """Crea flujos PCG64 independientes por replica via `SeedSequence.spawn`.

    Devuelve una lista de `numpy.random.Generator`, uno por replica.
    Las semillas negativas usan su magnitud en una rama separada; las
    no negativas conservan sus flujos originales.
    """
    import numpy as np

    if semilla < 0:
        secuencia = np.random.SeedSequence(-semilla, spawn_key=(1,))
    else:
        secuencia = np.random.SeedSequence(semilla)
    hijos = secuencia.spawn(n_replicas)
    return [np.random.Generator(np.random.PCG64(hijo)) for hijo in hijos]


def fuente_pcg64(generador):
    """Adapta un `numpy.random.Generator` a la fuente uniforme de `muestreo`.

    Devuelve un callable sin argumentos con valores en el intervalo abierto
    (0, 1): `Generator.random()` entrega [0, 1), asi que un 0,0 exacto se
    descarta (Box-Muller evalua ln(U)). Asi el LCG y PCG64 alimentan las
    mismas funciones de muestreo.
    """

    def fuente() -> float:
        while True:
            u = float(generador.random())
            if u > 0.0:
                return u

    return fuente


def _resumen_uniforme(valores: List[float]) -> Dict[str, float]:
    """Metricas rapidas de una muestra uniforme: media y autocorrelacion lag-1."""
    n = len(valores)
    media = sum(valores) / n
    var = sum((u - media) ** 2 for u in valores) / n
    if var == 0 or n < 2:
        autocorr = 0.0
    else:
        cov = sum(
            (valores[i] - media) * (valores[i + 1] - media) for i in range(n - 1)
        ) / (n - 1)
        autocorr = cov / var
    return {"media": media, "varianza": var, "autocorrelacion_lag1": autocorr}


def contraste_pcg64(semilla: int, n_muestras: int = 100_000) -> Dict[str, object]:
    """Compara metricas de un escenario pequeno entre el LCG y PCG64.

    Devuelve un diccionario con las metricas de cada generador y la diferencia
    absoluta entre ellas. Reporta diferencias explicitas, no un simple
    «coincide».
    """
    import numpy as np

    lcg = GeneradorLCG(semilla=semilla)
    muestra_lcg = [lcg.uniforme() for _ in range(n_muestras)]
    met_lcg = _resumen_uniforme(muestra_lcg)

    flujo = flujos_pcg64(semilla, 1)[0]
    muestra_pcg = list(np.asarray(flujo.random(n_muestras), dtype=float))
    met_pcg = _resumen_uniforme(muestra_pcg)

    diferencias = {
        clave: float(abs(met_lcg[clave] - met_pcg[clave]))
        for clave in ("media", "varianza", "autocorrelacion_lag1")
    }
    return {
        "n_muestras": n_muestras,
        "semilla": semilla,
        "lcg": met_lcg,
        "pcg64": met_pcg,
        "diferencias": diferencias,
    }


# --------------------------------------------------------------------------
# Arnes ejecutable: corre el diagnostico y escribe en results/diagnostico/.
# --------------------------------------------------------------------------
def ejecutar_diagnostico(
    semilla: int = 2024,
    n_muestras: int = 1_000_000,
    bins: int = 10,
    directorio: str = "results/diagnostico",
) -> Dict[str, object]:
    """Corre el diagnostico de calidad del LCG y lo contrasta con PCG64.

    Produce las cuatro medidas (media, chi-cuadrado/histograma, dispersion de
    pares sucesivos y autocorrelacion de rezago 1), registra constantes,
    semilla, periodo teorico y consumo, y escribe un informe JSON en
    `results/diagnostico/` (ruta ignorada por Git). Devuelve el informe.
    """
    import json
    import os

    from . import muestreo

    lcg = GeneradorLCG(semilla=semilla)
    muestra = lcg.uniformes(n_muestras)
    diag_lcg = muestreo.diagnostico_uniforme(muestra, bins=bins)

    contraste = contraste_pcg64(semilla=semilla, n_muestras=n_muestras)

    informe = {
        "generador": "LCG",
        "constantes": {"m": GeneradorLCG.M, "a": GeneradorLCG.A, "c": GeneradorLCG.C},
        "semilla": semilla,
        "periodo_teorico": lcg.periodo,
        "consumo": lcg.consumo,
        "n_muestras": n_muestras,
        "diagnostico_lcg": diag_lcg,
        "contraste_pcg64": contraste,
        "pendiente": (
            "Diagnostico completo (chi2 por intervalos, autocorrelaciones y "
            "decision LCG vs PCG64 para la corrida de precision) diferido al "
            "issue de seguimiento."
        ),
    }

    os.makedirs(directorio, exist_ok=True)
    ruta = os.path.join(directorio, f"diagnostico_semilla_{semilla}.json")
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(informe, fh, indent=2, ensure_ascii=False)
    informe["ruta"] = ruta
    return informe


def _imprimir_informe(informe: Dict[str, object]) -> None:
    d = informe["diagnostico_lcg"]  # type: ignore[index]
    c = informe["contraste_pcg64"]["diferencias"]  # type: ignore[index]
    print("=== Diagnostico del LCG ===")
    print(f"constantes: {informe['constantes']}")
    print(f"semilla: {informe['semilla']}  periodo teorico: {informe['periodo_teorico']}")
    print(f"consumo (uniformes): {informe['consumo']}")
    print(f"media: {d['media']:.6f}")
    print(f"chi2 ({d['gl']} gl): {d['chi2']:.4f}  histograma: {d['histograma']}")
    print(f"correlacion pares sucesivos: {d['correlacion_pares']:.6f}")
    print(f"autocorrelacion lag-1: {d['autocorrelacion_lag1']:.6f}")
    print("=== Contraste con PCG64 (diferencias absolutas) ===")
    print(f"media: {c['media']:.6e}  varianza: {c['varianza']:.6e}  "
          f"autocorr lag-1: {c['autocorrelacion_lag1']:.6e}")
    print(f"informe escrito en: {informe['ruta']}")


if __name__ == "__main__":  # pragma: no cover
    _imprimir_informe(ejecutar_diagnostico())
