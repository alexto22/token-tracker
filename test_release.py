"""Offline checks with temporary databases and fictional tasks only."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import demo
import pulse


class ReleaseChecks(unittest.TestCase):
    def worker(self, commands, sample=True, without_history=False):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            if without_history:
                demo.generate(home)
                (home / "thread_history_1.sqlite").unlink()
            result = subprocess.run(
                [sys.executable, "-B", str(Path(__file__).with_name("pulse.py"))]
                + (["--demo"] if sample else []),
                input="".join(c + "\n" for c in commands),
                capture_output=True,
                text=True,
                timeout=15,
                check=True,
                env=dict(os.environ, CODEX_HOME=folder, HOME=folder),
            )
            if sample:
                self.assertFalse(list(home.glob("**/*.sqlite")))
            return [json.loads(line) for line in result.stdout.splitlines()]

    def test_demo_totals_and_ranges(self):
        current, hour, day, week, month, all_data = self.worker(
            ["current", "hour", "day", "week", "month", "all"]
        )

        def total(d):
            return sum(sum(r[2:5]) for r in d["events"])

        self.assertEqual(total(current), 8260674)
        self.assertEqual(total(current), total(all_data))
        self.assertAlmostEqual(sum(x[8] for x in current["events"]), 38)
        self.assertEqual(
            [d["clock"] - d["start"] for d in (hour, day, week, month)],
            [3600, 86400, 604800, 2592000],
        )
        self.assertLess(total(hour), total(day))
        self.assertLess(total(day), total(current))
        self.assertNotIn("station labels", json.dumps(current))
        self.assertEqual(len(current["tasks"]), 86)

    def test_preview(self):
        (d,) = self.worker(["current"])
        key = next(k for k in d["tasks"] if k.startswith("demo-0-"))
        (item,) = self.worker(["p:" + key])
        self.assertIn("station labels", item["question"])
        self.assertIn("overlapping labels", item["reply"])

    def test_missing_state(self):
        (d,) = self.worker(["current"], sample=False)
        self.assertIn("No compatible Codex state", d["error"])

    def test_missing_history(self):
        (d,) = self.worker(["p:example"], sample=False, without_history=True)
        self.assertEqual(d["reply"], "Preview unavailable")

    def test_reset_boundary_and_jitter(self):
        with sqlite3.connect(":memory:") as c:
            pulse.setup(c)
            c.executemany(
                "insert into quota values(?,?,?)",
                [(100, 1000, 20), (149, 1001, 96), (150, 2000, 0)],
            )
            self.assertEqual(pulse.periods(c, 149)[1], 100)
            self.assertEqual(pulse.periods(c, 150)[1], 150)
            self.assertEqual(pulse.periods(c, 2000)[1], 2000)

    def test_hide_interface_metadata(self):
        self.assertEqual(
            pulse.preview_input(
                "[$example](/example/SKILL.md) Show this"
                "<send_user_message_question_reply>internal</send_user_message_question_reply>"
            ),
            "Show this",
        )
