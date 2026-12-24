import json
import shutil
import statistics
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyze_cycle_logs import DATA, analyze, validate_placements


class CycleMetrics(unittest.TestCase):
    def test_verified_run(self):
        cycles, events, comparison = analyze()
        self.assertEqual(cycles, [16.894, 16.786, 16.986, 18.302, 18.250, 18.410])
        self.assertEqual(round(statistics.mean(cycles), 3), 17.605)
        self.assertEqual(events[0], [4.076, 6.404, 8.688, 13.028, 17.952])
        self.assertEqual(events[-1][-1], 123.216)
        self.assertEqual([round(x, 2) for x in comparison], [82.63, 78.72, -4.74, 4.97])

    def test_invalid_records(self):
        for file, original, altered in [
            ("cycles.csv", ",50,0,", ",50,1,"),
            ("events.csv", "box,38208,1", "box,38208,0"),
            ("events.csv", "fixture,8688", "fixture,6000"),
            ("events.csv", "C2,13028", "C1,13028"),
            ("events.csv", "654e36a1", "00000000"),
            ("final_placements.json", '"detached": true', '"detached": false'),
            ("optimized.csv", "10004,1,0.000", "10004,1,1.000"),
        ]:
            with self.subTest(change=altered), tempfile.TemporaryDirectory(dir=DATA.parent) as tmp:
                data = shutil.copytree(DATA, Path(tmp) / "rundata")
                path = data / file
                raw = path.read_text(encoding="utf8")
                self.assertIn(original, raw)
                path.write_text(raw.replace(original, altered, 1), encoding="utf8")
                with self.assertRaises(ValueError):
                    analyze(data)

    def test_csv_rejects_bad_width_and_numeric_syntax(self):
        cases = [
            ("cycles.csv", ",1,4076.0", ",1,4076.0,extra", "incorrect number of fields"),
            ("events.csv", ",box,17952,0", ",box,17952", "incorrect number of fields"),
            ("baseline.csv", ",0.000,", ", 0.000,", "invalid numeric field dx_mm"),
            ("optimized.csv", ",75.3810,", ",NaN,", "invalid numeric field cycle_s"),
            ("events.csv", ",6404,", ",6_404,", "invalid numeric field virtual_ms"),
        ]
        for file, original, altered, error in cases:
            with self.subTest(file=file, change=altered), tempfile.TemporaryDirectory() as tmp:
                data = shutil.copytree(DATA, Path(tmp) / "rundata")
                path = data / file
                raw = path.read_text(encoding="utf-8")
                self.assertIn(original, raw)
                path.write_text(raw.replace(original, altered, 1), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, error):
                    analyze(data)

    def test_csv_rejects_duplicate_cycle_header_with_equal_row_widths(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = shutil.copytree(DATA, Path(tmp) / "rundata")
            path = data / "cycles.csv"
            header, *rows = path.read_text(encoding="utf-8").splitlines()
            altered = [f"cycle_s,{header}", *(f"99.0,{row}" for row in rows)]
            path.write_text("\n".join(altered) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unexpected CSV columns"):
                analyze(data)

    def test_placement_outside_box_fails(self):
        placements = json.loads((DATA / "final_placements.json").read_text(encoding="utf8"))
        placements[0]["actual_world_matrix_m"][12] += 1.0
        with self.assertRaisesRegex(ValueError, "outside box interior"):
            validate_placements(placements)

    def test_placement_at_another_grid_position_fails(self):
        placements = json.loads((DATA / "final_placements.json").read_text(encoding="utf8"))
        placements[0]["actual_world_matrix_m"][12:15] = placements[1]["actual_world_matrix_m"][12:15]
        with self.assertRaisesRegex(ValueError, "assigned grid cell"):
            validate_placements(placements)

    def test_placement_rotation_must_match_upright_orientation(self):
        placements = json.loads((DATA / "final_placements.json").read_text(encoding="utf8"))
        placements[0]["actual_world_matrix_m"][:12] = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
        with self.assertRaisesRegex(ValueError, "upright orientation"):
            validate_placements(placements)
