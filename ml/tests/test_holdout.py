import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ml.evaluation.holdout import validated_cases
from ml.evaluation.score_platforms import score


class HoldoutTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.row = dict(file="one.png", service="Swiggy Food", receipt="TEST-1",
                        date=None, month_day="03-14", items=[["Tea", 1, 50]],
                        fees=[0, 0, 0, 0, 0], total=50, review=True)
        (self.directory / "one.png").write_bytes(b"first")
        (self.directory / "two.png").write_bytes(b"second")

    def cases(self, rows, prior=()):
        (self.directory / "labels.json").write_text(json.dumps(rows))
        return validated_cases(self.directory, prior)

    def test_reject_development_overlap_and_duplicates(self):
        with self.assertRaises(ValueError):
            self.cases([self.row], {hashlib.sha256(b"first").digest()})
        for change in (dict(file="two.png"), dict(receipt="other")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.cases([self.row, {**self.row, **change}])

    def test_reject_external_path(self):
        with self.assertRaises(ValueError):
            self.cases([{**self.row, "file": "../other.png"}])

    def test_partial_date_must_match(self):
        case, _, _ = self.cases([self.row])[0]
        result = dict(case=vars(case), automatic=True, order=dict(
            receipt_month_day="03-14", review_reasons=["Receipt year missing"]))
        self.assertTrue(score(result)["date"])
        result["order"]["receipt_month_day"] = "03-15"
        self.assertFalse(score(result)["date"])
