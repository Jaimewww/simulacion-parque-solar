"""Generate the explanatory charts for the study report (SVG, standard library only).

Usage:

    python tools/graficos.py config/experimento/escenario-sintetico-base.json docs/graficas

The script recomputes a bounded sample with the same sampler and balance code the
study uses, so the charts never depend on hand-copied numbers. It writes:

- ``hist-ens-replica.svg``: energy not served per replica at the chosen capacity.
- ``hist-fraccion-dias.svg``: fraction of days with deficit per replica.
- ``hist-rachas.svg``: spell lengths by regime.
- ``hist-irradiancia.svg``: normalized irradiance by regime.
- ``hist-demanda.svg``: daily demand against the truncation bounds.
"""

from __future__ import annotations

import multiprocessing as mp
import sys
from math import ceil
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring

import numpy as np

from solar_sim.balance import balance_trajectory
from solar_sim.configuracion import cargar_configuracion
from solar_sim.escenarios import generate_trajectory

_WIDTH, _HEIGHT = 820, 440
_LEFT, _RIGHT, _TOP, _BOTTOM = 96, 780, 96, 370
_NS = "http://www.w3.org/2000/svg"


def _svg(title: str, subtitle: str) -> tuple[Element, Element]:
    svg = Element("svg", xmlns=_NS, viewBox=f"0 0 {_WIDTH} {_HEIGHT}", role="img")
    SubElement(svg, "title").text = title
    SubElement(svg, "rect", width=str(_WIDTH), height=str(_HEIGHT), fill="white")
    labels = SubElement(svg, "g", {"fill": "#172233", "font-family": "sans-serif", "font-size": "13"})
    SubElement(labels, "text", x=str(_LEFT), y="30", **{"font-size": "17", "font-weight": "bold"}).text = title
    SubElement(labels, "text", x=str(_LEFT), y="52", fill="#44515f").text = subtitle
    return svg, labels


def _axes(svg: Element, labels: Element, x_values: list[str], y_max: float, x_label: str, y_label: str) -> None:
    def line(x1, y1, x2, y2, stroke, width="1"):
        SubElement(svg, "line", x1=f"{x1:g}", y1=f"{y1:g}", x2=f"{x2:g}", y2=f"{y2:g}", stroke=stroke,
                   **{"stroke-width": width})

    line(_LEFT, _TOP, _LEFT, _BOTTOM, "#172233", "1.5")
    line(_LEFT, _BOTTOM, _RIGHT, _BOTTOM, "#172233", "1.5")
    for index in range(5):
        fraction = index / 4
        y = _BOTTOM - fraction * (_BOTTOM - _TOP)
        if index:
            line(_LEFT, y, _RIGHT, y, "#e3e8ee")
        SubElement(labels, "text", x=str(_LEFT - 10), y=f"{y + 4:g}", **{"text-anchor": "end"}).text = (
            f"{fraction * y_max:.4g}"
        )
    step = (_RIGHT - _LEFT) / max(1, len(x_values) - 1)
    for index, text in enumerate(x_values):
        x = _LEFT + index * step
        SubElement(labels, "text", x=f"{x:g}", y=str(_BOTTOM + 22), **{"text-anchor": "middle"}).text = text
    SubElement(labels, "text", x=str((_LEFT + _RIGHT) / 2), y=str(_BOTTOM + 46), **{"text-anchor": "middle"}).text = x_label
    rotated = SubElement(labels, "text", x="24", y=str((_TOP + _BOTTOM) / 2), **{"text-anchor": "middle"})
    rotated.set("transform", f"rotate(-90 24 {( _TOP + _BOTTOM) / 2})")
    rotated.set("fill", "#44515f")
    rotated.text = y_label


def svg_histogram(title: str, subtitle: str, values: list[float], bins: int, x_label: str, y_label: str,
                  color: str = "#2563eb", log_bins: bool = False) -> str:
    """Render a histogram as a self-contained SVG document."""
    if not values:
        raise ValueError("se requieren valores para el histograma")
    lo, hi = min(values), max(values)
    if lo == hi:
        hi = lo + 1.0
    if log_bins:
        base = 1.0
        lo = max(lo, 1e-6)
        edges = np.geomspace(lo, max(hi, lo * 1.0001), bins + 1).tolist()
    else:
        edges = [lo + (hi - lo) * index / bins for index in range(bins + 1)]
    counts = [0] * bins
    for value in values:
        position = 0
        while position < bins - 1 and value > edges[position + 1]:
            position += 1
        counts[position] += 1
    svg, labels = _svg(title, subtitle)
    ticks = [f"{edges[index]:.3g}" for index in (0, len(edges) // 2, len(edges) - 1)]
    _axes(svg, labels, ticks, max(counts), x_label, y_label)
    width = (_RIGHT - _LEFT) / bins
    span = max(counts)
    for index, count in enumerate(counts):
        height = (count / span) * (_BOTTOM - _TOP)
        SubElement(svg, "rect", x=f"{_LEFT + index * width + 1:g}", y=f"{_BOTTOM - height:g}",
                   width=f"{width - 2:g}", height=f"{height:g}", fill=color, opacity="0.85")
    return tostring(svg, encoding="unicode") + "\n"


def svg_grouped_bars(title: str, subtitle: str, groups: list[str], series: dict[str, list[float]],
                     x_label: str, y_label: str, colors: dict[str, str]) -> str:
    """Render grouped bars, one group per capacity."""
    svg, labels = _svg(title, subtitle)
    top = max(max(values) for values in series.values()) or 1.0
    _axes(svg, labels, groups, top, x_label, y_label)
    width = (_RIGHT - _LEFT) / len(groups)
    bar = width * 0.8 / len(series)
    for series_index, (name, values) in enumerate(series.items()):
        for index, value in enumerate(values):
            height = (value / top) * (_BOTTOM - _TOP)
            SubElement(svg, "rect", x=f"{_LEFT + index * width + width * 0.1 + series_index * bar:g}",
                       y=f"{_BOTTOM - height:g}", width=f"{bar - 1:g}", height=f"{height:g}",
                       fill=colors[name])
    legend_x = _LEFT
    for name, hex_color in colors.items():
        SubElement(svg, "rect", x=str(legend_x), y="68", width="14", height="10", fill=hex_color)
        SubElement(labels, "text", x=str(legend_x + 20), y="78").text = name
        legend_x += 190
    return tostring(svg, encoding="unicode") + "\n"


_STATE: dict = {}


def _init(config: dict, capacity: float, tolerance: float) -> None:
    _STATE.update(config=config, capacity=capacity, tolerance=tolerance)


def _replica(args: tuple[int, int]) -> tuple[list[float], list[float]]:
    start, stop = args
    config = _STATE["config"]
    seed, capacity, tolerance = config["semilla"], _STATE["capacity"], _STATE["tolerance"]
    unserved, fractions = [], []
    for index in range(start, stop):
        flow = np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed, spawn_key=(index,))))

        def uniform() -> float:
            while (value := flow.random()) == 0.0:
                pass
            return value

        trajectory = generate_trajectory(config, uniform)
        generation, demand = trajectory.balance_inputs()
        balance = balance_trajectory(
            generation, demand, capacity_kwh=capacity,
            initial_charge_kwh=config["s0"] * capacity, charge_efficiency=config["eta_c"],
            discharge_efficiency=config["eta_d"], outage_tolerance_kwh=tolerance,
            investment_usd_per_kwh=config["c_k"], penalty_usd_per_kwh=config["c_ens"],
        )
        unserved.append(balance.total_unserved_kwh)
        fractions.append(sum(day.unserved_kwh > tolerance for day in balance.days) / len(balance.days))
    return unserved, fractions


def _sample_trajectories(config: dict, replicas: int) -> tuple[list[int], dict[str, list[float]]]:
    spells: list[int] = []
    by_regime: dict[str, list[float]] = {"despejado": [], "nublado": []}
    demands: list[float] = []
    for index in range(replicas):
        flow = np.random.Generator(np.random.PCG64(np.random.SeedSequence(config["semilla"], spawn_key=(10_000 + index,))))
        previous = None
        run = 0
        for day in generate_trajectory(config, flow.random).days:
            if day.regime != previous:
                if run:
                    spells.append(run)
                previous, run = day.regime, 0
            run += 1
            by_regime[day.regime].append(day.irradiance)
            demands.append(day.demand_kwh)
        if run:
            spells.append(run)
    return spells, {**by_regime, "demanda": demands}


def main(config_path: str, output: str, *, workers: int = 20, replicas: int = 10_001,
         capacity: float | None = None, sample_replicas: int = 40) -> dict[str, str]:
    config = cargar_configuracion(config_path)
    target = Path(output)
    target.mkdir(parents=True, exist_ok=True)
    tolerance = config["tolerancia"]
    chosen = capacity if capacity is not None else 1185.1851851851854
    written: dict[str, str] = {}

    chunk = max(1, replicas // (workers * 4))
    bounds = [(start, min(start + chunk, replicas)) for start in range(0, replicas, chunk)]
    unserved: list[float] = []
    fractions: list[float] = []
    with mp.get_context("fork").Pool(workers, _init, (config, chosen, tolerance)) as pool:
        for part_unserved, part_fractions in pool.imap_unordered(_replica, bounds):
            unserved.extend(part_unserved)
            fractions.extend(part_fractions)

    scenario = f"{len(unserved):,} réplicas de {config['horizonte_dias']:,} días · K = {chosen:,.2f} kWh · ε = {tolerance:g} kWh"
    positive_unserved = [value for value in unserved if value > 0.0]
    positive_fractions = [100 * value for value in fractions if value > 0.0]
    files = {
        "hist-ens-replica.svg": svg_histogram(
            "Energía no servida por réplica en la capacidad de menor costo",
            f"{scenario} · {len(unserved) - len(positive_unserved):,} réplicas sin ENS (se excluyen de las barras)",
            positive_unserved, 24, "ENS acumulada por réplica (kWh, escala logarítmica)",
            "Número de réplicas", "#be123c", log_bins=True),
        "hist-fraccion-dias.svg": svg_histogram(
            "Fracción de días con déficit por réplica",
            f"{scenario} · {len(unserved) - len(positive_fractions):,} réplicas sin días con ENS (se excluyen)",
            positive_fractions, 24, "Días con ENS > ε en la réplica (% de 7.300 días)",
            "Número de réplicas", "#0f766e"),
    }
    spells, sample = _sample_trajectories(config, sample_replicas)
    files["hist-rachas.svg"] = svg_histogram(
        "Duración de las rachas climáticas",
        f"{sample_replicas} réplicas sintéticas de {config['horizonte_dias']:,} días · "
        f"despejado p = {config['regimenes']['despejado']['p']:g}, nublado p = {config['regimenes']['nublado']['p']:g}",
        spells, 15, "Duración de la racha (días)", "Número de rachas", "#7c3aed")
    files["hist-irradiancia.svg"] = svg_grouped_bars(
        "Irradiancia normalizada por régimen",
        f"Distribución Beta de los {sample_replicas * config['horizonte_dias']:,} días muestreados",
        [f"{index / 10:.1f}" for index in range(11)],
        {"despejado": _bucket(sample["despejado"], 10), "nublado": _bucket(sample["nublado"], 10)},
        "Irradiancia normalizada Iₜ", "Número de días",
        {"despejado": "#f59e0b", "nublado": "#475569"})
    files["hist-demanda.svg"] = svg_histogram(
        "Demanda diaria simulada",
        f"Normal({config['mu']:g}, {config['sigma']:g}²) truncada a "
        f"[{config['d_min']:g}, {config['d_max']:g}] kWh · {len(sample['demanda']):,} días",
        sample["demanda"], 20, "Demanda diaria (kWh)", "Número de días", "#1d4ed8")

    summary = {
        "replicas": len(unserved),
        "sin_ens": len(unserved) - len(positive_unserved),
        "mediana_ens_positiva_kwh": sorted(positive_unserved)[len(positive_unserved) // 2] if positive_unserved else 0.0,
        "max_ens_kwh": max(unserved) if unserved else 0.0,
        "rachas_observadas": len(spells),
        "racha_maxima_dias": max(spells) if spells else 0,
    }
    (target / "resumen-graficas.json").write_text(
        __import__("json").dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    written["resumen-graficas.json"] = str(target / "resumen-graficas.json")
    for name, content in files.items():
        (target / name).write_text(content, encoding="utf-8")
        written[name] = str(target / name)
    return written


def _bucket(values: list[float], bins: int) -> list[float]:
    counts = [0] * bins
    for value in values:
        index = min(bins - 1, int(value * bins))
        counts[index] += 1
    return counts


if __name__ == "__main__":
    generated = main(sys.argv[1], sys.argv[2])
    for name, path in generated.items():
        print(f"{name}: {path}")
