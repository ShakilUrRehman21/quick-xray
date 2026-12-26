"""Generate the human-readable results table from the independent run."""
from ml.evaluation.score_independent import OUT, METHODS
import json

LABELS = {'cord': 'CORD photographs', 'synthetic': 'Synthetic GST', 'regional': 'Regional GST',
          'public': 'Public samples pooled', 'delivery': 'Fictional delivery',
          'grocery': 'Fictional grocery', 'new_layouts': 'New layouts pooled',
          'project': 'Existing project fixtures'}


def table(report):
    rows = ['| Group | Images | Parser F1 | V3 F1 | Multilingual F1 | Fallback F1 | Correct totals |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for k,label in LABELS.items():
        if k not in report:
            continue
        group = report[k]
        scores = [f"{group[m]['f1']:.1%}" for m in METHODS]
        totals = f"{group['total_correct']}/{group['total_labeled']}"
        rows.append('| ' + ' | '.join([label,str(group['images']),*scores,totals]) + ' |')
    return '\n'.join(rows)


def detail(group):
    rows = ['| Method | Precision | Recall | F1 | 95% interval | Exact lists | Unseen names found |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for method in METHODS:
        r = group[method]
        prec = f"{r['precision']:.1%}" if r['precision'] is not None else 'n/a'
        lo,hi = r['f1_ci95']
        rows.append(f"| {method} | {prec} | {r['recall']:.1%} | {r['f1']:.1%} | "
                    f"{lo:.1%} to {hi:.1%} | {r['exact_receipts']}/{r['images']} | "
                    f"{r['unseen_hits']}/{r['unseen']} |")
    return '\n'.join(rows)


def main():
    report = json.loads((OUT/'independent.json').read_text())
    body = f"""# Offline receipt extraction benchmark

The models were frozen for this comparison. The public group contains 16 previously unused images each from CORD, synthetic GST and regional GST. The two original fictional suites each contain 12 orders. The existing project fixtures are a separate smoke test. Pooled rows reuse the preceding samples.

{table(report)}

## Public samples

{detail(report['public'])}

## New fictional layouts

{detail(report['new_layouts'])}

## Reading the results

- The parser uses the shared text parser directly, bypassing platform detection. V3 classifies OCR boxes. Multilingual adds Tesseract candidates. The exploratory fallback keeps any nonempty parser list and uses multilingual output for empty lists. It was proposed after inspecting the fictional suites.
- Product matches require exact normalized names and preserve duplicate counts. An exact list has all the correct names and no extras, ignoring order. Quantities and line prices are outside this score. Unseen names are absent from the training vocabulary.
- Totals are exact numeric matches from the shared parser, excluding missing labels. Neither name model predicts totals. The printed amount is used even for the intentionally mismatched fixture.
- The intervals resample whole receipts 5,000 times with seed 42. Small samples and repeated synthetic templates limit generalization. The fictional orders include JPEG compression, rotation, quantity markers, packaging sizes and free delivery. They do not establish performance on real app screenshots.
"""
    (OUT/'independent.md').write_text(body, encoding='utf8')
    print(body)


if __name__ == '__main__':
    main()
