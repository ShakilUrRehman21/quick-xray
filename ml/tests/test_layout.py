import unittest
import numpy as np

from ml.training.cache_layout import samples
from backend.receipt_ml.layout_model import features, fit, initialize, names, forward


class LayoutTests(unittest.TestCase):
    def test_sample_separation(self):
        data = {s: {k: range(100) for k in ('train', 'validation', 'test')}
                for s in ('cord', 'synthetic')}
        selection = list(samples(data))
        self.assertEqual(selection, list(samples(data)))
        self.assertEqual(len({p for _, _, _, p in selection}), 40)
        self.assertEqual({s for s, k, _, _ in selection if k == 'train'}, {'synthetic'})
        self.assertFalse(any(k == 'validation' for _, k, _, _ in selection))

    def test_update_and_inference(self):
        boxes = [[0, 0, 80, 10, 'Product'], [120, 0, 135, 10, '42']]
        rng = np.random.default_rng(7)
        x = features(boxes)
        weights = initialize(x.shape[1], rng)
        before = forward(weights, x)[1]
        fit(weights, x, np.array([True, False]), rng, epochs=30, rate=.02)
        after = forward(weights, x)[1]
        self.assertGreater(after[0], before[0])
        self.assertLess(after[1], before[1])
        self.assertEqual(names(weights, boxes), ['Product'])
        self.assertEqual(names(weights, []), [])


if __name__ == '__main__':
    unittest.main()
