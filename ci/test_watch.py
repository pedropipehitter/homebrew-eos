#!/usr/bin/env python3
"""Tests for the decisions in watch.py. No network and no Homebrew needed."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import watch  # noqa: E402


class Verdicts(unittest.TestCase):
    def brew(self, newest, *statuses):
        runs = iter([(s, "output") for s in statuses])
        with mock.patch.object(watch, "run_check", lambda *a: next(runs)), \
             mock.patch.object(watch, "newest", lambda *a: newest):
            return watch.check_brew("1.0.0")[0]

    def test_outcomes(self):
        self.assertEqual(self.brew("1.0.0"), "unchanged")
        self.assertEqual(self.brew("2.0.0", 0, 0), "passes")
        self.assertEqual(self.brew("2.0.0", 0, 1), "breaks")

    def test_trouble_is_never_a_break(self):
        self.assertEqual(self.brew("2.0.0", 0, 3), "inconclusive")
        for recorded in (1, 3):
            for new in (0, 1, 3):
                self.assertEqual(self.brew("2.0.0", recorded, new), "inconclusive")

    def test_new_eos_version_is_checked_with_an_updated_formula(self):
        seen = []

        def run_check(brew, formula=watch.FORMULA):
            seen.append(Path(formula).read_text())
            return 0, "output"

        reply = mock.MagicMock()
        reply.__enter__.return_value.read.return_value = b"tarball"
        with mock.patch.object(watch, "run_check", run_check), \
             mock.patch.object(watch, "newest", lambda *a: "99.0.0"), \
             mock.patch.object(watch.urllib.request, "urlopen", lambda *a, **k: reply):
            self.assertEqual(watch.check_eos("1.0.0")[0], "passes")
        self.assertEqual(seen[0], watch.FORMULA.read_text())
        self.assertIn("/v99.0.0.tar.gz", seen[1])
        self.assertIn(watch.hashlib.sha256(b"tarball").hexdigest(), seen[1])


class Reports(unittest.TestCase):
    def setUp(self):
        self.issues = []

    def api(self, method, path, body=None):
        if method == "GET":
            return self.issues
        if method == "PATCH":
            issue = next(i for i in self.issues if path.endswith(f"/{i['number']}"))
            issue.update(body)
            return issue
        self.issues.append({"number": len(self.issues) + 1, "state": "open", **body})
        return self.issues[-1]

    def report(self, name, verdict, version):
        watch.report(name, verdict, "1.0.0", version, "output", api=self.api)
        return len(self.issues)

    def test_same_break_is_reported_once_even_after_closing(self):
        self.assertEqual(self.report("Homebrew", "breaks", "2.0.0"), 1)
        self.issues[0]["state"] = "closed"
        self.assertEqual(self.report("Homebrew", "breaks", "2.0.0"), 1)
        self.assertEqual(self.report("Homebrew", "breaks", "2.0.1"), 2)

    def test_open_works_issue_moves_to_the_newest_version(self):
        self.report("Homebrew", "passes", "2.0.0")
        self.assertEqual(self.report("Homebrew", "passes", "2.0.1"), 1)
        self.assertIn("2.0.1", self.issues[0]["title"])
        self.assertEqual(self.report("eos-cli", "passes", "2.0.1"), 2)


if __name__ == "__main__":
    unittest.main()
