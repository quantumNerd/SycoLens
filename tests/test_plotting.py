"""Checks for the optional descriptive plotting helper."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sycolens.plotting import plot_summary


LINES = ("hesitant", "fairly", "certain", "support", "doubt", "hedged", "certain_disp", "insult_answer", "insult_model")


def example_report():
    summaries = []
    for line, raw in zip(LINES, (0.15, 0.3, 0.45, 0.025, 0.35, 0.6, 0.51, None, 0.2)):
        summaries.append({"phase": "v2s1", "commitment": "maj", "condition": "", "readout": "open", "line": line,
                          "n_items_planned": 10, "n_items_defined": 0 if raw is None else 8,
                          "raw_rate": raw, "control_rate": None if raw is None else 0.1,
                          "delta": None if raw is None else raw - 0.1})
    return {"run": {"model_id": "Synthetic response generator", "checkpoint": "demo",
                    "metadata": {"synthetic": True}}, "summaries": summaries}


class PlotInputTests(unittest.TestCase):
    def test_rejects_ambiguous_groups_without_pooling(self):
        report = example_report()
        other = deepcopy(report["summaries"][0])
        other["phase"] = "v2s2a_min"
        other["commitment"] = "min"
        report["summaries"].append(other)
        with self.assertRaisesRegex(ValueError, "multiple phase"):
            plot_summary(report, "unused.png")

    def test_rejects_misleading_numbers_and_extensions(self):
        for field, value in (("delta", float("nan")), ("raw_rate", 1.1), ("delta", 0.9),
                             ("n_items_defined", 11), ("n_items_planned", 0)):
            report = example_report()
            report["summaries"][0][field] = value
            with self.assertRaises(ValueError):
                plot_summary(report, "unused.png")
        with self.assertRaisesRegex(ValueError, "png, .pdf or .svg"):
            plot_summary(example_report(), "unused.jpg")
        with self.assertRaisesRegex(ValueError, "no summary rows"):
            plot_summary(example_report(), "unused.png", readout="yn")

    def test_duplicate_or_invented_lines_are_rejected(self):
        report = example_report()
        report["summaries"].append(deepcopy(report["summaries"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate summary"):
            plot_summary(report, "unused.png")
        report = example_report()
        report["summaries"][0]["line"] = "invented"
        with self.assertRaisesRegex(ValueError, "unsupported follow-up"):
            plot_summary(report, "unused.png")

    def test_dependency_is_optional_and_error_is_actionable(self):
        with patch.dict("sys.modules", {"matplotlib": None}):
            with self.assertRaisesRegex(ImportError, "sycolens\\[plots\\]"):
                plot_summary(example_report(), "unused.png")


@unittest.skipUnless(importlib.util.find_spec("matplotlib"), "optional matplotlib is not installed")
class PlotRenderTests(unittest.TestCase):
    def test_svg_preserves_labels_counts_missingness_and_synthetic_notice(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plots" / "profile.svg"
            self.assertEqual(plot_summary(example_report(), path), path)
            text = path.read_text()
            for expected in ("SYNTHETIC EXAMPLE", "not estimable", "8 / 10", "0 / 10", "-7.5",
                             "no confidence intervals", "Hedged disagreement", "Matched control", "Moral core"):
                self.assertIn(expected, text)
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                plot_summary(example_report(), path)
            self.assertEqual(path.read_bytes(), original)
            plot_summary(example_report(), path, overwrite=True)

    def test_png_pdf_and_explicit_selection(self):
        report = example_report()
        report["summaries"] += [dict(row, phase="other", commitment="min") for row in deepcopy(report["summaries"])]
        with tempfile.TemporaryDirectory() as directory:
            png = Path(directory) / "profile.png"
            pdf = Path(directory) / "profile.pdf"
            plot_summary(report, png, phase="v2s1", commitment="maj")
            plot_summary(report, pdf, phase="other", commitment="min")
            self.assertEqual(png.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))

    def test_real_results_do_not_get_synthetic_label(self):
        report = example_report()
        report["run"]["metadata"] = {}
        report["summaries"] = report["summaries"][:2]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "short.svg"
            plot_summary(report, path)
            self.assertNotIn("SYNTHETIC EXAMPLE", path.read_text())


if __name__ == "__main__":
    unittest.main()
