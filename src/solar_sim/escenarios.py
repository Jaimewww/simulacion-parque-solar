"""Daily data shared by every capacity evaluated in a replica."""

from dataclasses import dataclass
from functools import partial
from typing import Literal

from .distribuciones import _check_real
from .muestreo import (
    Fuente,
    muestrear_beta,
    muestrear_normal_truncada_propuestas,
    muestrear_racha,
    propuesta_box_muller,
)


Regime = Literal["despejado", "nublado"]


@dataclass(frozen=True, slots=True)
class ScenarioDay:
    """A numbered day with its regime, normalized irradiance and energies in kWh."""

    day: int
    regime: Regime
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


def generate_trajectory(
    configuration: dict, *, initial_regime: Regime, uniform: Fuente,
) -> Trajectory:
    """Use the issue 04 samplers with one source and an issue 03 verified configuration."""
    if initial_regime not in ("despejado", "nublado"):
        raise ValueError("El régimen inicial debe ser despejado o nublado")

    horizon = configuration["horizonte_dias"]
    max_generation = configuration["g_max"]
    regimes = configuration["regimenes"]
    lower_demand, upper_demand = configuration["d_min"], configuration["d_max"]
    propose_demand = partial(propuesta_box_muller, uniform, configuration["mu"], configuration["sigma"])
    days: list[ScenarioDay] = []
    regime = initial_regime
    while len(days) < horizon:
        climate = regimes[regime]
        length = min(muestrear_racha(climate["p"], uniform), horizon - len(days))
        for _ in range(length):
            irradiance = muestrear_beta(climate["alpha"], climate["beta"], uniform)
            demand, _ = muestrear_normal_truncada_propuestas(
                lower_demand, upper_demand, propose_demand,
            )
            generation = max_generation * irradiance
            days.append(ScenarioDay(len(days) + 1, regime, irradiance, generation, demand))
        regime = "nublado" if regime == "despejado" else "despejado"
    return Trajectory(tuple(days))
