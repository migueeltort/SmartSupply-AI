"""Check public evidence without loading transactions, weights or prediction rows."""

import unittest
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from smartsupply.forecasting import final_charts as charts

PUBLIC = Path("docs/evaluation")
FIGURES = (
    "abc bias history mae pattern progression rmse routes tails totals "
    "volume_band wape weeks"
).split()


class TestFinalCharts(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name) / "evaluation"
        self.out.mkdir()
        for name in ("frozen", "fits", "results", "timing", "validation", "search"):
            copyfile(PUBLIC / f"{name}.json", self.out / f"{name}.json")
        for study in ("baselines", "ml"):
            (self.out.parent / study).mkdir()
            copyfile(
                PUBLIC.parent / study / "metrics.json",
                self.out.parent / study / "metrics.json",
            )

    def test_public_report_is_reproducible(self) -> None:
        charts.render(self.out)
        self.assertEqual({p.stem for p in self.out.glob("*.svg")}, set(FIGURES))
        for name in FIGURES:
            path = self.out / f"{name}.svg"
            self.assertEqual(path.read_bytes(), (PUBLIC / path.name).read_bytes())
            self.assertRegex(path.read_text(encoding="utf-8"), r"<title>[^<]+</title>")

    def test_changed_evidence_blocks_rendering(self) -> None:
        for name in ("frozen", "fits", "search", "validation", "results"):
            with self.subTest(name=name):
                path = self.out / f"{name}.json"
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaisesRegex(ValueError, "Unexpected"):
                    charts.render(self.out)
                path.write_bytes(original)
                self.assertFalse(list(self.out.glob("*.svg")))

    def test_publish_rejects_modified_rows(self) -> None:
        (self.out / "predictions.csv").write_text("invalid")
        with self.assertRaisesRegex(ValueError, "Final output mismatch"):
            charts.publish(
                self.out, self.out, charts.read_json(self.out / "results.json")
            )

    def test_audited_final_digest_and_panel(self) -> None:
        path = self.out / "results.json"
        self.assertEqual(
            charts.checksum(path),
            "4b808bd4618c21b6a788bad02da2e0abb0f1208281af5376af6c822ec5ecb494",
        )
        results = charts.read_json(path)
        self.assertEqual(results["outcome"], "criteria not met")
        for model in charts.MODELS:
            scores = results["scores"][model]
            self.assertEqual((scores["n"], scores["volume"]), (15590, 710592))
            weeks = [v[model] for v in results["weeks"].values()]
            self.assertEqual(len(weeks), 4)
            self.assertAlmostEqual(
                sum(w["mae"] * w["n"] for w in weeks) / scores["n"], scores["mae"]
            )

    def test_development_budget_and_closed_labels(self) -> None:
        fits = charts.read_json(self.out / "fits.json")["fits"]
        frozen = charts.read_json(self.out / "frozen.json")
        validation = charts.read_json(self.out / "validation.json")
        self.assertEqual(len(fits), 46)
        self.assertEqual(validation["selected"], frozen["selected"])
        self.assertEqual(validation["environment"]["versions"], frozen["versions"])
        self.assertTrue(all(validation["checks"]["Hybrid"].values()))
        inner = [f for f in fits if f["origin"] < frozen["dates"]["initial_end"]]
        self.assertEqual(len(inner), 30)
        self.assertEqual(sum(len(f["features"]) == 20 for f in inner), 18)
        for fit in fits:
            self.assertEqual(fit["status"], "complete")
            self.assertLessEqual(fit["label_end"], fit["origin"])
            if fit["origin"] >= frozen["dates"]["initial_end"]:
                spec = frozen["models"][fit["family"]]
                self.assertEqual(fit["parameters"], spec["parameters"])
                self.assertEqual(fit["features"], spec["features"])
