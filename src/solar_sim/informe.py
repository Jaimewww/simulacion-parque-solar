"""Export common-grid study results as CSV, SVG and reproducibility data."""
import csv
import json
from importlib.metadata import version
from pathlib import Path
from platform import python_version
from xml.etree.ElementTree import Element, SubElement, tostring

from .estudio import MIN_PRECISION_REPLICAS, PRECISION_THRESHOLD, StudyResult


_COLUMNS = (
    "capacity_kwh", "deterministic_ens_kwh", "stochastic_mean_ens_kwh", "deterministic_cost_usd",
    "stochastic_expected_cost_usd", "outage_probability", "outage_standard_error", "replicas",
    "conservative_standard_error", "selected", "deficit_day_fraction", "deficit_day_fraction_standard_error",
)


def _chart(
    title: str, unit: str, capacities: tuple[float, ...],
    deterministic: tuple[float, ...], stochastic: tuple[float, ...],
) -> str:
    width, height = 760, 400
    left, right, top, bottom = 102, 724, 82, 337
    xmax = capacities[-1]
    ymax = max((*deterministic, *stochastic)) or 1.0
    svg = Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox=f"0 0 {width} {height}", role="img")
    SubElement(svg, "title").text = title
    SubElement(svg, "rect", width=str(width), height=str(height), fill="white")
    labels = SubElement(svg, "g", {"fill": "#172233", "font-family": "sans-serif", "font-size": "13"})

    def label(x: float, y: float, text: str, anchor: str = "start") -> None:
        SubElement(labels, "text", x=f"{x:g}", y=f"{y:g}", attrib={"text-anchor": anchor}).text = text

    def line(x1: float, y1: float, x2: float, y2: float, stroke: str) -> None:
        SubElement(svg, "line", x1=f"{x1:g}", y1=f"{y1:g}", x2=f"{x2:g}", y2=f"{y2:g}", stroke=stroke)

    label(left, 24, title)
    label(left, 70, unit)
    label((left + right) / 2, 383, "Capacidad de batería K (kWh)", "middle")
    for index in range(5):
        fraction = index / 4
        y = bottom - fraction * (bottom - top)
        x = left + fraction * (right - left)
        line(left, y, right, y, "#dce2ea")
        label(left - 9, y + 4, f"{fraction * ymax:.4g}", "end")
        label(x, bottom + 24, f"{fraction * xmax:.4g}", "middle")
    line(left, top, left, bottom, "#172233")
    line(left, bottom, right, bottom, "#172233")
    for legend_x, name, color, values in (
        (left, "Determinístico", "#2563eb", deterministic),
        (left + 150, "Estocástico", "#be123c", stochastic),
    ):
        line(legend_x, 45, legend_x + 18, 45, color)
        label(legend_x + 24, 49, name)
        points = [
            (left + (capacity / xmax) * (right - left), bottom - (value / ymax) * (bottom - top))
            for capacity, value in zip(capacities, values, strict=True)
        ]
        SubElement(svg, "polyline", points=" ".join(f"{x:.2f},{y:.2f}" for x, y in points),
                   fill="none", stroke=color, **{"stroke-width": "2"})
        for x, y in points:
            SubElement(svg, "circle", cx=f"{x:.2f}", cy=f"{y:.2f}", r="3", fill=color)
    return tostring(svg, encoding="unicode") + "\n"


def _write_text(path: Path, content: str) -> None:
    with path.open("x", encoding="utf-8") as stream:
        stream.write(content)


def write_report(result: StudyResult, config: dict, output: Path, command: str) -> dict:
    """Create the report in a fresh directory; never replace an existing report."""
    stochastic = result.stochastic.by_capacity
    deterministic = result.deterministic
    capacities = tuple(row.capacity_kwh for row in stochastic)
    if tuple(row.capacity_kwh for row in deterministic) != capacities:
        raise ValueError("Los modelos no comparten la misma malla de capacidades")
    ens = _chart(
        "Energía no servida por capacidad", "ENS acumulada (kWh)", capacities,
        tuple(row.unserved_kwh for row in deterministic), tuple(row.mean_unserved_kwh for row in stochastic),
    )
    cost = _chart(
        "Costo total por capacidad", "Costo (USD)", capacities,
        tuple(row.cost_usd for row in deterministic), tuple(row.cost.total_cost_usd for row in stochastic),
    )
    optimum = result.stochastic.minimum
    summary = {
        "mode": result.mode, "config_type": config["tipo"], "generator": result.generator,
        "seed": result.seed, "horizon_days": result.horizon_days, "command": command,
        "python_version": python_version(), "numpy_version": version("numpy"),
        "elapsed_seconds": result.elapsed_seconds, "uniform_draws": result.uniform_draws,
        "reproducible": result.reproducible, "requested_replicas": result.requested_replicas,
        "replicas": result.replicas, "conservative_standard_error": result.conservative_standard_error,
        "precision_threshold": PRECISION_THRESHOLD, "precision_target_replicas": MIN_PRECISION_REPLICAS,
        "precision_target_met": result.precision_target_met, "capacities_kwh": list(capacities),
        "selected_capacity_kwh": optimum.capacity_kwh, "selected_outage_probability": optimum.outage_probability,
        "selected_stochastic_cost_usd": optimum.cost.total_cost_usd,
        "selected_deficit_day_fraction": optimum.deficit_day_fraction,
        "selected_deficit_day_fraction_standard_error": optimum.deficit_day_fraction_standard_error,
    }
    config_json = json.dumps(config, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    summary_json = json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n"

    output.mkdir(exist_ok=False)
    with (output / "capacidades.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(_COLUMNS)
        for fixed, random in zip(deterministic, stochastic, strict=True):
            writer.writerow((
                random.capacity_kwh, fixed.unserved_kwh, random.mean_unserved_kwh,
                fixed.cost_usd, random.cost.total_cost_usd, random.outage_probability,
                random.outage_standard_error, random.replicas, result.conservative_standard_error,
                int(random.capacity_kwh == optimum.capacity_kwh), random.deficit_day_fraction,
                random.deficit_day_fraction_standard_error,
            ))
    _write_text(output / "ens.svg", ens)
    _write_text(output / "costo.svg", cost)
    _write_text(output / "configuracion.json", config_json)
    _write_text(output / "resumen.json", summary_json)
    return summary
