from collections import Counter
from pathlib import Path
import tempfile
import unittest

import numpy as np

from ml.training.cache_layout import samples
from backend.receipt_ml.context_model import load, predict, save, train_text
from backend.receipt_ml.layout_model import features, initialize
from ml.training.train_context import count, reference
from ml.training.train_layout import separate_labels


class ContextTests(unittest.TestCase):
    def test_split_isolation(self):
        data = {s: {k: range(100) for k in ('train', 'validation', 'test')}
                for s in ('cord', 'synthetic')}
        selection = list(samples(data, expanded=True))
        self.assertEqual(Counter(k for _, k, _, _ in selection),
                         Counter(train=62, validation=16, test=20))
        self.assertEqual([r for r in selection if r[1] == 'test'],
                         [r for r in samples(data) if r[1] == 'test'])
        self.assertEqual(len({p for *_, p in selection}), len(selection))

    def test_split_keys(self):
        line = dict(category='total.total_price', words=[
            dict(is_key=1, text='Amount'), dict(is_key=0, text='20')])
        values, keys = separate_labels([line])
        self.assertEqual(values['words'][0]['text'], '20')
        self.assertEqual(keys['category'], 'key')

    def test_wrapped_name(self):
        gold = reference('cord', {'gt_parse': {'menu': {'nm': ['Green', 'Tea']}}})
        self.assertEqual(gold, Counter(greentea=1))

    def test_unseen_duplicates(self):
        gold = reference('cord', {'gt_parse': {'menu': [{'nm': 'Tea'}, {'nm': 'Tea'}, {'nm': 'Pie'}]}})
        stats = count(gold, ['TEA', 'Pie', 'Pie'], {'pie'})
        self.assertEqual((stats['unseen'], stats['unseen_hits']), (2, 1))
        self.assertEqual(stats['matched'], 2)
        self.assertEqual(stats['exact_receipts'], 0)

    def test_checkpoint(self):
        boxes = [[0, 0, 70, 10, 'Tea'], [0, 12, 70, 22, 'Amount']]
        net = initialize(features(boxes).shape[1], np.random.default_rng(1))
        model = (net, train_text([('Tea', True), ('Amount', False)]), 4., 0.)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'model.npz'
            save(path, model)
            restored = load(path)
        self.assertEqual(predict(restored, boxes), ['Tea'])
        self.assertEqual(predict(restored, []), [])
