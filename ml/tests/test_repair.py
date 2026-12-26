import unittest
from collections import Counter

from ml.training.cache_layout import samples
from backend.receipt_ml.repair import Vocabulary


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.vocab = Vocabulary({'greenapples': 'Green Apples', 'juice500ml': 'Juice 500ml'})

    def test_conservative(self):
        self.assertEqual(self.vocab.clean('Juice 300ml', .8), 'Juice 300ml')
        self.assertEqual(self.vocab.clean('10 kg Flour', .8), '10 kg Flour')
        self.assertEqual(self.vocab.clean('Unknown fruit', .8), 'Unknown fruit')
        self.assertEqual(self.vocab.clean('2 x Green Applcs', .8), 'Green Apples')
        self.assertEqual(self.vocab.clean('2\u00d7Pear', .8), 'Pear')
        self.assertEqual(self.vocab.clean('Green Applcs', 1), 'Green Applcs')

    def test_separated_by_price_columns(self):
        first = [[0, 0, 60, 10, 'Green']]
        columns = [[i*100, 0, i*100+30, 10, '25'] for i in range(1, 8)]
        joined = self.vocab.repair(first + columns + [[0,12,60,22,'Apples']], .9)
        self.assertEqual(joined[0][-1], 'Green Apples')
        self.assertEqual(len(joined), 8)
        self.assertEqual(self.vocab.clean('Green Apples x 2', .9), 'Green Apples')
        self.assertEqual(self.vocab.clean('Juice 5O0ml', .8), 'Juice 500ml')

    def test_join_once(self):
        boxes = [[0, 0, 40, 10, 'Green'], [0, 11, 60, 21, 'Apples'], [100, 0, 130, 10, '25']]
        self.assertEqual([b[4] for b in self.vocab.repair(boxes, .9)], ['Green Apples', '25'])
        self.assertEqual(boxes[0][4], 'Green')

    def test_ambiguous(self):
        v = Vocabulary({'applemint': 'Apple Mint', 'applemist': 'Apple Mist'})
        self.assertEqual(v.clean('Apple Mixt', .8), 'Apple Mixt')

    def test_calibration_counts_duplicates(self):
        from unittest.mock import patch
        import numpy as np
        from ml.training.train_rounds import tune
        boxes = [[0,0,30,10,'Tea'], [0,15,30,25,'Tea']]
        with patch('ml.training.train_rounds.signals', return_value=np.array([[1.,0.],[1.,0.]])):
            result = tune(None, None, [('example', boxes, Counter(tea=1))], self.vocab)
        self.assertAlmostEqual(result[0], 2 / 3)

    def test_held_out_sample(self):
        groups = {s: {r: range(100) for r in ('train','validation','test')}
                  for s in ('cord','synthetic')}
        groups.update({s: {'evaluation_train': range(24)} for s in ('regional','injection')})
        old = {p for *_, p in samples(groups, expanded=True)}
        new = list(samples(groups, extended=True))
        fresh = [s for s,r,_,p in new if p not in old and r in ('test','evaluation_train')]
        self.assertEqual(Counter(fresh), Counter({s: 6 for s in groups}))
