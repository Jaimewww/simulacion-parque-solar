"""Run a solar study from a validated JSON file."""
import argparse
import json
import shlex
import sys
from pathlib import Path

from .configuracion import cargar_configuracion
from .estudio import run_pilot, run_precision
from .informe import write_report


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(
        prog="python -m solar_sim",
        description="Ejecuta el piloto LCG o estima la precisión con PCG64 y exporta el informe.",
    )
    parser.add_argument("mode", choices=("pilot", "precision"), help="Modo de estudio")
    parser.add_argument("--config", required=True, type=Path, help="Configuración JSON con procedencia")
    parser.add_argument("--output", required=True, type=Path, help="Directorio nuevo para CSV, gráficas y metadatos")
    parser.add_argument("--replica-limit", type=int, help="Límite de réplicas para una corrida de precisión acotada")
    options = parser.parse_args(arguments)
    if options.mode == "pilot" and options.replica_limit is not None:
        parser.error("--replica-limit solo se admite en precision")
    try:
        if options.output.exists() or options.output.is_symlink():
            raise FileExistsError(f"el directorio de salida ya existe: {options.output}")
        if not options.output.parent.is_dir():
            raise FileNotFoundError(f"no existe el directorio padre: {options.output.parent}")
        config = cargar_configuracion(options.config)
        study = (
            run_pilot(config) if options.mode == "pilot"
            else run_precision(config, replica_limit=options.replica_limit)
        )
        summary = write_report(
            study, config, options.output, shlex.join(("python", "-m", "solar_sim", *arguments)),
        )
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(summary, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
