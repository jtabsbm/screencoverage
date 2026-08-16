"""Tests for ScreenCoverage. Run: python -m unittest discover -s tests -v"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from screencoverage.parser import ScreenplayParser, SCENE_HEADING_RE
from screencoverage.shots import ShotListGenerator
from screencoverage.continuity import ContinuityChecker
from screencoverage.budget import BudgetEstimator
from screencoverage.coverage import CoverageReport
from screencoverage.pdfwriter import PDFWriter
from screencoverage.report_pdf import build_pdf
from screencoverage import build_report

SAMPLE = (ROOT / "examples" / "the_meeting.txt").read_text()

TWO_SCENE = """INT. OFFICE - DAY

MARK sits at his desk. The phone rings. He answers.

MARK
Hello?

EXT. PARKING LOT - NIGHT

A car pulls in. Mark gets out and runs toward the door.
"""


class TestParser(unittest.TestCase):
    def test_heading_regex(self):
        for line in ["INT. COFFEE SHOP - MORNING", "EXT. CITY ROOFTOP - NIGHT",
                     "INT./EXT. CAR - DAY", "I/E. BORDER - DUSK"]:
            self.assertTrue(SCENE_HEADING_RE.match(line), line)
        for line in ["INTO THE WOODS", "INTERIOR", "EXTREMELY LOUD"]:
            self.assertFalse(SCENE_HEADING_RE.match(line), line)

    def test_sample_parses_four_scenes(self):
        p = ScreenplayParser()
        scenes = p.parse(SAMPLE)
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0].scene_type, "INT")
        self.assertEqual(scenes[0].location, "COFFEE SHOP")
        self.assertEqual(scenes[0].time_of_day, "MORNING")
        self.assertEqual(scenes[2].scene_type, "EXT")
        self.assertEqual(scenes[2].time_of_day, "SUNSET")

    def test_characters_extracted(self):
        p = ScreenplayParser()
        p.parse(SAMPLE)
        self.assertIn("SARAH", p.characters)
        self.assertIn("JAMES", p.characters)
        # non-cue all-caps noise should not become characters
        self.assertNotIn("INT", p.characters)

    def test_two_scene_characters(self):
        p = ScreenplayParser()
        scenes = p.parse(TWO_SCENE)
        self.assertEqual(scenes[0].characters, ["MARK"])
        self.assertEqual(scenes[1].characters, [])  # no dialogue cue in scene 2

    def test_locations_dedup(self):
        p = ScreenplayParser()
        p.parse(SAMPLE)
        self.assertEqual(len(p.locations), 3)  # ROOFTOP appears twice

    def test_page_floor_eighths(self):
        p = ScreenplayParser()
        scenes = p.parse(TWO_SCENE)
        for s in scenes:
            self.assertGreaterEqual(s.estimated_pages, 0.125)

    def test_slashes_and_crlf(self):
        p = ScreenplayParser()
        scenes = p.parse(TWO_SCENE.replace("\n", "\r\n"))
        self.assertEqual(len(scenes), 2)

    def test_empty_script(self):
        p = ScreenplayParser()
        self.assertEqual(p.parse(""), [])

    def test_no_time_of_day(self):
        p = ScreenplayParser()
        scenes = p.parse("INT. BASEMENT\n\nIt is dark.\n")
        self.assertEqual(scenes[0].location, "BASEMENT")


class TestShots(unittest.TestCase):
    def test_every_scene_has_establishing_and_closer(self):
        p = ScreenplayParser()
        scenes = p.parse(SAMPLE)
        gen = ShotListGenerator()
        for s in scenes:
            shots = gen.generate(s)
            self.assertGreaterEqual(len(shots), 3)
            self.assertEqual(shots[0]["shot_type"], "WIDE")
            self.assertTrue(shots[0]["subject"].startswith("Establishing"))
            # unique sequential shot numbers
            nums = [sh["shot_number"] for sh in shots]
            self.assertEqual(len(nums), len(set(nums)))
            self.assertEqual(shots[-1]["subject"], "Scene closer")

    def test_character_coverage(self):
        p = ScreenplayParser()
        scenes = p.parse(SAMPLE)
        shots = ShotListGenerator().generate(scenes[0])  # SARAH + JAMES
        mediums = [s for s in shots if s["shot_type"] == "MEDIUM"]
        closes = [s for s in shots if s["shot_type"] == "CLOSE"]
        self.assertEqual(len(mediums), 2)
        self.assertEqual(len(closes), 2)

    def test_action_keyword_adds_tracking(self):
        p = ScreenplayParser()
        scenes = p.parse(TWO_SCENE)  # "runs" in scene 2
        shots = ShotListGenerator().generate(scenes[1])
        self.assertTrue(any(s["camera_move"] == "TRACKING" for s in shots))

    def test_device_keyword_adds_insert(self):
        p = ScreenplayParser()
        scenes = p.parse(SAMPLE)  # phone/laptop
        shots = ShotListGenerator().generate(scenes[0])
        self.assertTrue(any(s["shot_type"] == "INSERT" for s in shots))

    def test_scene_shots_attached(self):
        p = ScreenplayParser()
        scenes = p.parse(SAMPLE)
        gen = ShotListGenerator()
        gen.generate_all(scenes)
        self.assertTrue(all(s.shots for s in scenes))


class TestContinuity(unittest.TestCase):
    def test_time_mismatch_detected(self):
        p = ScreenplayParser()
        p.parse(SAMPLE)  # ROOFTOP at SUNSET then NIGHT
        issues = ContinuityChecker(p).check_all()
        mismatch = [i for i in issues if i["type"] == "location_time_mismatch"]
        self.assertEqual(len(mismatch), 1)
        self.assertEqual(mismatch[0]["location"], "CITY ROOFTOP")

    def test_character_gap_detected(self):
        script = "\n\n".join([
            "INT. A - DAY\n\nANNA\nHello there.",
            "INT. B - DAY\n\nBILL\nHi.",
            "INT. C - DAY\n\nCARL\nHey.",
            "INT. D - DAY\n\nDAVE\nYo.",
            "INT. E - DAY\n\nANNA\nBack again.",
        ])
        p = ScreenplayParser()
        p.parse(script)
        issues = ContinuityChecker(p).check_all()
        gaps = [i for i in issues if i["type"] == "character_gap"
                and i["character"] == "ANNA"]
        self.assertEqual(len(gaps), 1)
        self.assertEqual(gaps[0]["gap_scenes"], 3)

    def test_singleton_flagged(self):
        p = ScreenplayParser()
        p.parse(SAMPLE)
        issues = ContinuityChecker(p).check_all()
        singles = {i["character"] for i in issues
                   if i["type"] == "singleton_character"}
        self.assertEqual(singles, set())  # both leads appear multiple times

    def test_clean_script(self):
        script = ("INT. A - DAY\n\nANNA\nHi.\n\nEXT. A - DAY\n\n"
                  "ANNA\nBye.")
        p = ScreenplayParser()
        p.parse(script)
        issues = ContinuityChecker(p).check_all()
        self.assertEqual(
            [i for i in issues if i["type"] == "location_time_mismatch"], [])


class TestBudget(unittest.TestCase):
    def test_budget_totals_consistent(self):
        p = ScreenplayParser()
        p.parse(SAMPLE)
        ShotListGenerator().generate_all(p.scenes)
        b = BudgetEstimator(p).estimate()
        self.assertEqual(b["estimated_total"],
                         sum(b["cost_breakdown"].values()))
        self.assertEqual(b["total_scenes"], 4)
        self.assertGreater(b["estimated_total"], 0)
        self.assertEqual(b["estimated_shoot_days"], 1)

    def test_shoot_days_ceiling(self):
        # 30+ pages -> > 5 pages/day -> 7 days
        scene = "INT. ROOM %d - DAY\n\n%s\n\nMARK\nTalk talk talk.\n"
        script = "\n\n".join(
            scene % (i, "word " * 260) for i in range(1, 33))
        p = ScreenplayParser()
        p.parse(script)
        b = BudgetEstimator(p).estimate()
        self.assertGreaterEqual(b["total_pages"], 30)
        self.assertEqual(b["estimated_shoot_days"], 7)

    def test_custom_rates(self):
        p = ScreenplayParser()
        p.parse(SAMPLE)
        b = BudgetEstimator(p, rates={"crew_day_rate": 0, "location_fee": 0,
                                      "equipment_per_day": 0,
                                      "post_per_minute": 0}).estimate()
        self.assertEqual(b["estimated_total"], 0)

    def test_suggestions_mention_shared_location(self):
        p = ScreenplayParser()
        p.parse(SAMPLE)  # ROOFTOP shared
        b = BudgetEstimator(p).estimate()
        self.assertTrue(any("CITY ROOFTOP" in s
                            for s in b["cost_saving_suggestions"]))


class TestReport(unittest.TestCase):
    def test_build_report_shape(self):
        r = build_report(SAMPLE, project_name="The Meeting")
        self.assertEqual(r["project_name"], "The Meeting")
        self.assertEqual(r["summary"]["total_scenes"], 4)
        self.assertEqual(r["summary"]["total_locations"], 3)
        self.assertGreaterEqual(r["summary"]["total_shots"], 20)
        for sc in r["scenes"]:
            self.assertIn("shots", sc)
            self.assertGreater(len(sc["shots"]), 0)
        self.assertIsInstance(r["continuity_issues"], list)
        self.assertIn("estimated_total", r["budget_estimate"])

    def test_json_serializable(self):
        r = build_report(SAMPLE)
        json.dumps(r)  # must not raise


class TestPDF(unittest.TestCase):
    def test_pdfwriter_valid_header_and_eof(self):
        pdf = PDFWriter("t")
        pdf.text(54, 700, "hello world")
        out = pdf.finish()
        self.assertTrue(out.startswith(b"%PDF-1.3"))
        self.assertIn(b"%%EOF", out[-10:])
        self.assertIn(b"xref", out)

    def test_wrapping_and_pagination(self):
        pdf = PDFWriter("t")
        y = 700
        for _ in range(200):
            y = pdf.text(54, y, "wrap " * 30, max_width=500) - 4
        self.assertGreater(len(pdf.pages), 3)

    def test_build_pdf_output(self):
        r = build_report(SAMPLE, project_name="The Meeting")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "out.pdf")
            build_pdf(r, path)
            data = Path(path).read_bytes()
            self.assertGreater(len(data), 2000)
            self.assertTrue(data.startswith(b"%PDF-1.3"))
            self.assertIn(b"%%EOF", data[-10:])
            # page count appears in the page tree
            m = re.search(rb"/Count (\d+)", data)
            self.assertTrue(m)
            self.assertGreaterEqual(int(m.group(1)), 2)


class TestCLI(unittest.TestCase):
    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            script = os.path.join(d, "s.txt")
            out = os.path.join(d, "s.pdf")
            jsn = os.path.join(d, "s.json")
            Path(script).write_text(SAMPLE)
            r = subprocess.run(
                [sys.executable, "-m", "screencoverage", script,
                 "--project", "The Meeting", "--out", out, "--json", jsn],
                capture_output=True, text=True, cwd=str(ROOT))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(os.path.exists(out))
            data = Path(out).read_bytes()
            self.assertTrue(data.startswith(b"%PDF-1.3"))
            # JSON matches terminal report numbers
            rep = json.loads(Path(jsn).read_text())
            self.assertEqual(rep["summary"]["total_scenes"], 4)
            self.assertIn(f"scenes {rep['summary']['total_scenes']}",
                          r.stdout)
            self.assertIn(f"${rep['budget_estimate']['estimated_total']:,}",
                          r.stdout)

    def test_cli_missing_file_exit_2(self):
        r = subprocess.run(
            [sys.executable, "-m", "screencoverage", "/nonexistent/x.txt"],
            capture_output=True, text=True, cwd=str(ROOT))
        self.assertEqual(r.returncode, 2)
        self.assertIn("not found", r.stderr)

    def test_cli_quiet(self):
        with tempfile.TemporaryDirectory() as d:
            script = os.path.join(d, "s.txt")
            out = os.path.join(d, "s.pdf")
            Path(script).write_text(SAMPLE)
            r = subprocess.run(
                [sys.executable, "-m", "screencoverage", script,
                 "--out", out, "--quiet"],
                capture_output=True, text=True, cwd=str(ROOT))
            self.assertEqual(r.returncode, 0)
            self.assertEqual(r.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
