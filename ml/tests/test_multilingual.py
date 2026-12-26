import unittest
from ml.training.cache_layout import samples
from ml.evaluation.multilingual import key, descriptions, supplement, measure
from backend.receipt_ml.repair import Vocabulary
from collections import Counter


def words(s):
    return [[0,0,10,10,w,90.] for w in s.split()]


class MultilingualTests(unittest.TestCase):
    def test_vowel_marks(self):
        self.assertNotEqual(key('कि'), key('की'))
        self.assertNotEqual(key('ಕಾ'), key('ಕಿ'))
        self.assertEqual(key('क़'), key('क़'))

    def test_table_description(self):
        rows = [words('Invoice No: 12345'), words('1 | ಹಸಿರು ಚಹಾ 1234 2 PCS 30 60')]
        self.assertEqual(list(descriptions(rows)), ['ಹಸಿರು ಚಹಾ'])
        self.assertEqual(supplement([], rows, Vocabulary({}), .9), ['ಹಸಿರು ಚಹಾ'])

    def test_stacked_rows_and_repeats(self):
        rows = [words('हरी चाय'), words('2 BOX x 13.00 26.00')] * 2
        names = supplement(['हरी चाय'], rows, Vocabulary({}), .9)
        self.assertEqual(names, ['हरी चाय'] * 2)
        self.assertEqual(measure(Counter({key('हरी चाय'):1}), names)['indic_hits'], 1)

    def test_no_duplicate_from_mixed_ocr(self):
        rows = [words('1 Green Tea ೪ 0902 1 BOX 10 10')]
        self.assertEqual(supplement(['Green Tea'], rows, Vocabulary({}), .9), ['Green Tea'])

    def test_holdout(self):
        groups = {s: {r: range(100) for r in ('train','validation','test')}
                  for s in ('cord','synthetic')}
        groups.update({s: {'evaluation_train': range(24)} for s in ('regional','injection')})
        old = {p for *_,p in samples(groups, extended=True)}
        new = {p for *_,p in samples(groups, holdout=True)}
        self.assertFalse(old & new)
        self.assertEqual(len(new), 24)
        reserve = {p for *_,p in samples(groups, reserve=True)}
        self.assertFalse((old | new) & reserve)
        self.assertEqual(len(reserve), 8)
