"""Daily data shared by every capacity evaluated in a replica."""

from dataclasses import dataclass
from typing import Literal

from .configuracion import ErrorConfiguracion, validar_para_ejecucion
from .distribuciones import _check_real
from .muestreo import (
    Fuente, muestrear_beta, muestrear_normal_truncada_propuestas, muestrear_racha,
    propuesta_box_muller,
)


@dataclass(frozen=True, slots=True)
class ScenarioDay:
    """A numbered day with its regime, normalized irradiance and energies in kWh."""

    day: int
    regime: Literal["despejado", "nublado"]
    irradiance: float
    generation_kwh: float
    demand_kwh: float

    def __post_init__(self) -> None:
        if isinstance(self.day, bool) or not isinstance(self.day, int) or self.day < 1:
            raise ValueError("El día debe ser un entero positivo")
        if self.regime not in ("despejado", "nublado"):
            raise ValueError("El régimen debe ser despejado o nublado")
        _check_real("irradiance", self.irradiance)
        if not 0 <= self.irradiance <= 1:
            raise ValueError("La irradiancia normalizada debe estar en [0, 1]")
        for name, value in (("generation_kwh", self.generation_kwh), ("demand_kwh", self.demand_kwh)):
            _check_real(name, value)
            if value < 0:
                raise ValueError(f"{name} debe ser no negativo (kWh)")


@dataclass(frozen=True, slots=True)
class Trajectory:
    """One nonempty replica in consecutive daily order, starting at day 1."""

    days: tuple[ScenarioDay, ...]

    def __post_init__(self) -> None:
        days = tuple(self.days)
        if not days or any(day.day != index for index, day in enumerate(days, start=1)):
            raise ValueError("La trayectoria debe contener días consecutivos a partir de 1")
        object.__setattr__(self, "days", days)

    def balance_inputs(self) -> tuple[tuple[float, ...], tuple[float, ...]]:
        """Return the daily generation and demand series in kWh."""
        return (
            tuple(day.generation_kwh for day in self.days),
            tuple(day.demand_kwh for day in self.days),
        )


def generate_trajectory(config: dict, uniform: Fuente) -> Trajectory:
    """Generate one complete replica with an injected open-interval uniform source.

    Weather controls spell length and irradiance only. Every day samples demand
    from the same truncated Normal, regardless of the active regime.
    """
    validar_para_ejecucion(config)
    if "clima_inicial" not in config:
        raise ErrorConfiguracion("clima_inicial", "se requiere para generar una trayectoria")

    horizon = config["horizonte_dias"]
    regime = config["clima_inicial"]
    regimes = config["regimenes"]
    max_generation = config["g_max"]
    mean_demand, std_demand = config["mu"], config["sigma"]
    min_demand, max_demand = config["d_min"], config["d_max"]

    def propose_demand() -> float:
        return propuesta_box_muller(uniform, mean_demand, std_demand)

    days: list[ScenarioDay] = []
    while len(days) < horizon:
        shapes = regimes[regime]
        # Cap iteration at the horizon even if the sampled spell is enormous.
        remaining = min(horizon - len(days), muestrear_racha(shapes["p"], uniform))
        for _ in range(remaining):
            irradiance = muestrear_beta(shapes["alpha"], shapes["beta"], uniform)
            demand, _ = muestrear_normal_truncada_propuestas(min_demand, max_demand, propose_demand)
            days.append(ScenarioDay(len(days) + 1, regime, irradiance, max_generation * irradiance, demand))
        regime = "nublado" if regime == "despejado" else "despejado"
    return Trajectory(tuple(days))
