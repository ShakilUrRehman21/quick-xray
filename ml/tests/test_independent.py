import unittest
from unittest.mock import patch

from ml.training.cache_layout import samples
from ml.evaluation.collect_independent import selection
from ml.evaluation.receipt_suites import cases
from backend.receipt_ml.repair import Vocabulary
from ml.evaluation.score_independent import METHODS, compare, record, summarize


class IndependentTests(unittest.TestCase):
    def test_no_overlap_with_prior_rounds(self):
        data = {'cord':{'test':range(100)}, 'synthetic':{'test':range(197)},
                'regional':{'evaluation_train':range(40)}, 'injection':{'evaluation_train':range(24)}}
        previous = {job[:3] for mode in ('extended', 'holdout', 'reserve')
                    for job in samples(data, **{mode: True})}
        selected = list(selection(data))
        self.assertEqual(len(set(selected)), 48)
        self.assertFalse(set(selected) & previous)

    def test_fixture_accounting(self):
        orders = list(cases())
        self.assertEqual(len(orders), 24)
        for _, _, items, subtotal, delivery, total in orders:
            self.assertEqual(sum(q*p for _,q,p in items), subtotal)
            self.assertEqual(subtotal + delivery + 8 - 20, total)

    def test_fallback_preserves_parser_and_duplicate_counts(self):
        vocab = Vocabulary({})
        pred = dict(names=['Pear'], boxes=[], tess=[], total=10)
        with patch('ml.evaluation.score_independent.predict', return_value=['Apple']):
            outputs = compare(pred, None, vocab, .8)
            self.assertEqual(outputs['fallback'], ['Pear'])
            pred['names'] = []
            self.assertEqual(compare(pred, None, vocab, .8)['fallback'], ['Apple'])
        row = record(pred, outputs, ['Pear', 'Pear'], 10, vocab)
        report = summarize([row])
        self.assertEqual(report['parser']['matched'], 1)
        self.assertEqual(report['parser']['f1'], .6667)
        self.assertEqual(report['total_correct'], 1)
        self.assertEqual(report['paired_f1_delta_ci95'], [0.,0.])

    def test_missing_reference_total(self):
        pred = dict(names=[], boxes=[], tess=[], total=None)
        vocab = Vocabulary({})
        stats = record(pred, {m: [] for m in METHODS}, ['Coffee'], None, vocab)
        self.assertEqual(stats['total_correct'], 0)
        self.assertEqual(stats['total_labeled'], 0)
        self.assertIsNone(summarize([stats])['parser']['precision'])
