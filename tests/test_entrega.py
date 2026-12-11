import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]


class DeliveryTests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run(
            (sys.executable, "-m", "solar_sim", *map(str, args)), cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, check=False, timeout=30,
        )

    def test_synthetic_pilot_and_precision_export_comparable_results(self):
        with tempfile.TemporaryDirectory() as scratch:
            work = Path(scratch)
            config_path = work / "scenario.json"
            config = json.loads((ROOT / "config/prueba/balance.json").read_text(encoding="utf-8"))
            config.update(horizonte_dias=7300, replicas=4)
            config_path.write_text(json.dumps(config), encoding="utf-8")

            for mode, generator, replicas, extra in (
                ("pilot", "LCG", 1, ()), ("precision", "PCG64", 2, ("--replica-limit", "2")),
            ):
                with self.subTest(mode=mode):
                    output = work / mode
                    args = (mode, "--config", config_path, "--output", output, *extra)
                    process = self.cli(*args)
                    self.assertEqual(process.returncode, 0, process.stderr)
                    self.assertEqual(process.stderr, "")
                    self.assertEqual({item.name for item in output.iterdir()}, {
                        "capacidades.csv", "ens.svg", "costo.svg", "resumen.json", "configuracion.json",
                    })
                    summary = json.loads(process.stdout)
                    self.assertEqual(json.loads((output / "resumen.json").read_text()), summary)
                    self.assertEqual(json.loads((output / "configuracion.json").read_text()), config)
                    self.assertEqual((summary["generator"], summary["replicas"], summary["horizon_days"]), (generator, replicas, 7300))
                    self.assertEqual(summary["config_type"], "prueba")
                    self.assertFalse(summary["precision_target_met"])
                    self.assertIn(f"python -m solar_sim {mode}", summary["command"])
                    with (output / "capacidades.csv").open(encoding="utf-8", newline="") as stream:
                        reader = csv.DictReader(stream)
                        rows = list(reader)
                    self.assertEqual(reader.fieldnames, [
                        "capacity_kwh", "deterministic_ens_kwh", "stochastic_mean_ens_kwh", "deterministic_cost_usd",
                        "stochastic_expected_cost_usd", "outage_probability", "outage_standard_error", "replicas",
                        "conservative_standard_error", "selected", "deficit_day_fraction",
                        "deficit_day_fraction_standard_error",
                    ])
                    self.assertTrue(all(0 <= float(row["deficit_day_fraction"]) <= 1 for row in rows))
                    selected = next(row for row in rows if row["selected"] == "1")
                    self.assertEqual(summary["selected_deficit_day_fraction"], float(selected["deficit_day_fraction"]))
                    if mode == "pilot":
                        self.assertTrue(all(row["deficit_day_fraction_standard_error"] == "" for row in rows))
                        self.assertIsNone(summary["selected_deficit_day_fraction_standard_error"])
                    else:
                        self.assertTrue(all(0 <= float(row["deficit_day_fraction_standard_error"]) <= 0.5 for row in rows))
                        self.assertEqual(summary["selected_deficit_day_fraction_standard_error"],
                                         float(selected["deficit_day_fraction_standard_error"]))
                    self.assertGreaterEqual(len(rows), 5)
                    self.assertEqual([float(row["capacity_kwh"]) for row in rows], summary["capacities_kwh"])
                    self.assertEqual({row["replicas"] for row in rows}, {str(replicas)})
                    self.assertTrue(all(0 <= float(row["outage_probability"]) <= 1 for row in rows))
                    self.assertTrue(all(row["deterministic_ens_kwh"] and row["deterministic_cost_usd"] for row in rows))
                    self.assertEqual(sum(row["selected"] == "1" for row in rows), 1)
                    for name in ("ens.svg", "costo.svg"):
                        svg = ElementTree.parse(output / name).getroot()
                        self.assertEqual(svg.tag, "{http://www.w3.org/2000/svg}svg")
                        self.assertEqual(len(svg.findall("{http://www.w3.org/2000/svg}polyline")), 2)
                    if mode == "pilot":
                        self.assertTrue(summary["reproducible"])
                        self.assertGreater(summary["uniform_draws"], 0)
                        self.assertTrue(all(row["outage_standard_error"] == "" for row in rows))
                    else:
                        self.assertEqual(summary["requested_replicas"], 4)

    def test_cli_rejects_pending_configuration_and_never_overwrites_output(self):
        with tempfile.TemporaryDirectory() as scratch:
            target = Path(scratch) / "output"
            template = ROOT / "config/experimento/piloto.json"
            rejected = self.cli("pilot", "--config", template, "--output", target)
            self.assertEqual((rejected.returncode, rejected.stdout), (2, ""))
            self.assertIn("parámetros pendientes", rejected.stderr)
            self.assertFalse(target.exists())
            target.mkdir()
            existing = target / "resumen.json"
            existing.write_text("do not overwrite", encoding="utf-8")
            rejected = self.cli("pilot", "--config", template, "--output", target)
            self.assertEqual((rejected.returncode, rejected.stdout), (2, ""))
            self.assertIn("ya existe", rejected.stderr)
            self.assertEqual(list(target.iterdir()), [existing])
            self.assertEqual(existing.read_text(), "do not overwrite")
