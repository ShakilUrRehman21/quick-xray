import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend.receipt_ml import suggest
from backend.receipt_ml.suggest import suggestions


class SuggestedItems(unittest.TestCase):
    def test_cache_reuses_weights_but_forgets_receipt_tokens(self):
        self.addCleanup(suggest._checkpoint.cache_clear)
        with TemporaryDirectory() as tmp, patch.object(suggest, "load") as load, \
                patch.object(suggest, "predict", return_value=[]):
            folder = Path(tmp) / "rounds"
            folder.mkdir()
            weights = folder / "best.npz"
            weights.touch()
            (folder / "vocabulary.json").write_text("{}")
            (folder / "config.json").write_text('{"cutoff": 0.9}')
            payload = dict(boxes=[[0, 0, 50, 10, "Coffee"]], existing=[], text="Coffee")
            for _ in range(2):
                suggest.infer(payload, b"", Path(tmp))
                self.assertEqual(suggest.Vocabulary.nearest.cache_info().currsize, 0)
            self.assertEqual(load.call_count, 1)
            changed = weights.stat().st_mtime + 5
            os.utime(weights, (changed, changed))
            suggest.infer(payload, b"", Path(tmp))
            self.assertEqual(load.call_count, 2)

    def test_anchored_table(self):
        row = '1 Green Tea 0902 2 BOX 40.00 80.00 5 4.00'
        header = 'Details HSN Qty Unit Rate Taxable\n'
        self.assertEqual(suggestions(['Green Tea'], [], header+row),
                         [dict(raw_name='Green Tea', quantity=2, total_price=80)])
        self.assertEqual(suggestions(['Green Tea'], [], row), [dict(raw_name='Green Tea')])

    def test_no_guessed_amounts(self):
        for text in ('Tea\n2 BOX x 35.00 75.00', 'Tea\n2 BOX x 35.00',
                     'Tea\n2 BOX x 35.00 70.00\nTea\n1 BOX x 35.00 35.00'):
            self.assertEqual(suggestions(['Tea'], [], text), [dict(raw_name='Tea')])

    def test_stacked_price_and_duplicate(self):
        self.assertEqual(suggestions(['Milk','Milk'], ['Milk'], 'Milk 90.00\n3 PCS x 30.00'),
                         [dict(raw_name='Milk',quantity=3,total_price=90)])
