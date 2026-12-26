import unittest
from ml.evaluation.benchmark import score


class BenchmarkTests(unittest.TestCase):
    def test_wrong_total_and_repeated_names(self):
        row = {'label': {'line_items': [{'description': 'Green tea'}] * 2,
                         'totals': {'grand_total': '1,23,456.70'}}}
        result = score(row, {'text': '12.03.2025 Green Tea 1,23,456.70',
                             'names': ['Green-Tea'], 'total': 45}, False)
        self.assertEqual(result['total_correct'], 0)
        self.assertEqual(result['names_matched'], 1)
        self.assertEqual(result['labeled_names'], 2)

    def test_single_cord_item_and_currency(self):
        data = {'menu': {'nm': 'Coffee'}, 'total': {'total_price': 'Rp 9.500,00'}}
        row = {'ground_truth': {'gt_parse': data}}
        result = score(row, {'text': 'coffee 9.500', 'total': 9500.0}, True)
        self.assertEqual(result['total_correct'], 1)
        del data['total']
        self.assertEqual(score(row, {}, True)['labeled_totals'], 0)


if __name__ == '__main__':
    unittest.main()
