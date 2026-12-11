import importlib.util
import math
import unittest
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("graficos", ROOT / "tools" / "graficos.py")
graficos = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(graficos)

NS = {"s": "http://www.w3.org/2000/svg"}


class ChartTests(unittest.TestCase):
    def bars(self, svg):
        root = ElementTree.fromstring(svg)
        # The first rect is the white background.
        return root.findall("s:rect", NS)[1:]

    def test_histogram_has_one_bar_per_bin(self):
        svg = graficos.svg_histogram("T", "Sub", [0.0, 1.0, 1.0, 2.0, 3.0], 4, "x", "y")
        root = ElementTree.fromstring(svg)
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        self.assertEqual(len(self.bars(svg)), 4)
        texts = [text.text for text in root.findall(".//s:text", NS)]
        self.assertIn("T", texts)
        self.assertIn("Sub", texts)

    def test_histogram_scales_to_the_largest_bin(self):
        svg = graficos.svg_histogram("T", "Sub", [0.0, 0.0, 0.0, 9.0], 4, "x", "y")
        heights = [float(rect.get("height")) for rect in self.bars(svg)]
        self.assertEqual(len(heights), 4)
        self.assertEqual(max(heights), graficos._BOTTOM - graficos._TOP)
        self.assertEqual(heights[0], max(heights))
        self.assertEqual(sum(1 for height in heights if height == 0.0), 2)

    def test_log_histogram_handles_positive_range_and_small_values(self):
        svg = graficos.svg_histogram("T", "Sub", [1e-6, 1e-3, 1.0, 1e3], 3, "x", "y", log_bins=True)
        self.assertEqual(len(self.bars(svg)), 3)

    def test_histogram_rejects_empty_input(self):
        with self.assertRaises(ValueError):
            graficos.svg_histogram("T", "Sub", [], 4, "x", "y")

    def test_grouped_bars_render_every_series(self):
        svg = graficos.svg_grouped_bars(
            "T", "Sub", ["a", "b"], {"uno": [1, 2], "dos": [2, 1]}, "x", "y",
            {"uno": "#000000", "dos": "#ffffff"},
        )
        rects = self.bars(svg)
        self.assertEqual(len([rect for rect in rects if rect.get("y") != "68"]), 4)
        self.assertEqual(len([rect for rect in rects if rect.get("y") == "68"]), 2)
        self.assertIn("uno", [text.text for text in ElementTree.fromstring(svg).findall(".//s:text", NS)])

    def test_bucket_counts_days_into_normalized_bins(self):
        self.assertEqual(graficos._bucket([0.0, 0.05, 0.55, 1.0], 10)[0], 2)
        self.assertEqual(graficos._bucket([0.0, 0.05, 0.55, 1.0], 10)[5], 1)
        self.assertEqual(graficos._bucket([0.0, 0.05, 0.55, 1.0], 10)[9], 1)


if __name__ == "__main__":
    unittest.main()
