"""Tests for the access review agent and its exceptions handling.

Run from the project folder:  python3 -m unittest discover -s tests -v
Standard library only.
"""
import csv
import os
import sys
import tempfile
import unittest
from datetime import date

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "agent"))

import access_review_agent as agent  # noqa: E402

AS_OF = date(2026, 12, 6)
CLEAN = os.path.join(ROOT, "data")
NOISY = os.path.join(ROOT, "data", "noisy")


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


class CleanDataTests(unittest.TestCase):
    def test_clean_data_produces_116_findings(self):
        hr = read(os.path.join(CLEAN, "hr_feed.csv"))
        acc = read(os.path.join(CLEAN, "app_access.csv"))
        self.assertEqual(len(agent.evaluate(hr, acc, AS_OF)), 116)

    def test_planted_issues_are_all_detected(self):
        hr = read(os.path.join(CLEAN, "hr_feed.csv"))
        acc = read(os.path.join(CLEAN, "app_access.csv"))
        key = read(os.path.join(CLEAN, "answer_key.csv"))
        found = {(f["user_id"], f["rule"]) for f in agent.evaluate(hr, acc, AS_OF)}
        for row in key:
            self.assertIn((row["user_id"], row["rule"]), found)


class ValidationTests(unittest.TestCase):
    def test_missing_columns_are_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            bad = os.path.join(d, "hr.csv")
            with open(bad, "w") as f:
                f.write("employee_id,department\nE1,IT\n")
            ok = os.path.join(CLEAN, "app_access.csv")
            _, _, errors = agent.validate(bad, ok)
            self.assertTrue(any("missing columns" in e for e in errors))

    def test_bad_date_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            acc = os.path.join(d, "acc.csv")
            with open(acc, "w") as f:
                f.write("user_id,app,role,enabled,last_login\nE1,ERP,User,TRUE,12/01/2026\n")
            _, _, errors = agent.validate(os.path.join(CLEAN, "hr_feed.csv"), acc)
            self.assertTrue(any("YYYY-MM-DD" in e for e in errors))


class ExceptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hr = read(os.path.join(NOISY, "hr_feed.csv"))
        cls.acc = read(os.path.join(NOISY, "app_access.csv"))
        cls.raw = agent.evaluate(cls.hr, cls.acc, AS_OF)
        cls.exceptions = agent.load_exceptions(os.path.join(NOISY, "exceptions.csv"))
        cls.kept, cls.suppressed = agent.apply_exceptions(cls.raw, cls.exceptions, AS_OF)
        cls.manifest = read(os.path.join(NOISY, "trap_manifest.csv"))

    def _keys(self, findings):
        return {(f["user_id"], f["rule"]) for f in findings}

    def test_raw_run_flags_every_legitimate_trap(self):
        # Without exceptions, the legitimate cases are false positives
        raw_keys = self._keys(self.raw)
        for m in self.manifest:
            if m["expected"] == "suppress":
                self.assertIn((m["user_id"], m["rule"]), raw_keys, m)

    def test_approved_exceptions_suppress_exactly_the_legitimate_traps(self):
        kept_keys = self._keys(self.kept)
        for m in self.manifest:
            key = (m["user_id"], m["rule"])
            if m["expected"] == "suppress":
                self.assertNotIn(key, kept_keys, f"should be suppressed: {m}")
            else:
                self.assertIn(key, kept_keys, f"should still flag: {m}")

    def test_expired_exception_does_not_suppress(self):
        expired = [m for m in self.manifest if m["trap"] == "expired exception"]
        self.assertEqual(len(expired), 1)
        self.assertIn((expired[0]["user_id"], "sod_conflict"), self._keys(self.kept))

    def test_suppressed_findings_carry_approval_evidence(self):
        self.assertTrue(self.suppressed)
        for s in self.suppressed:
            self.assertTrue(s["approved_by"])
            self.assertTrue(s["expires_on"] >= "2026-12-06")

    def test_exceptions_file_rejects_missing_approver(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "exc.csv")
            with open(path, "w") as f:
                f.write("user_id,app,rule,approved_by,reason,expires_on\n"
                        "E1,ERP,orphan, ,no owner,2027-01-01\n")
            with self.assertRaises(ValueError):
                agent.load_exceptions(path)


if __name__ == "__main__":
    unittest.main()
