"""Train on annotated CORD boxes and fine-tune on weakly labeled GST OCR boxes."""
import argparse
import json
import os
from collections import Counter
import numpy as np

from ml.evaluation.benchmark import normalize, score
from ml.training.cache_layout import samples
from backend.receipt_ml.layout_model import features, fit, initialize, names
from ml.prepare import DATA, load_receipts


def separate_labels(lines):
    # OCR generally places footer labels and amounts in separate boxes.
    for line in lines:
        for key in (0, 1):
            words = [w for w in line['words'] if bool(w.get('is_key')) == key]
            if words:
                yield dict(words=words, category=line['category'] if not key else 'key')


def cord_data(rows, exclude, separate=False, text_examples=None):
    inputs, targets = [], []
    for idx, raw in enumerate(rows['ground_truth']):
        if f'cord/train/{idx}' in exclude:
            continue
        boxes = []
        lines = json.loads(raw)['valid_line']
        for line in separate_labels(lines) if separate else lines:
            words = line['words']
            if not words:
                continue
            xs = [w['quad'][f'x{i}'] for w in words for i in range(1, 5)]
            ys = [w['quad'][f'y{i}'] for w in words for i in range(1, 5)]
            boxes.append([min(xs), min(ys), max(xs), max(ys), ' '.join(w['text'] for w in words)])
            targets.append(line['category'] == 'menu.nm')
            if text_examples is not None:
                text_examples.append((boxes[-1][-1], targets[-1]))
        if boxes:
            inputs.append(features(boxes))
    print('CORD training images', len(inputs), 'boxes', len(targets), flush=True)
    return np.vstack(inputs), np.array(targets)


def gst_data(collections):
    inputs, targets = [], []
    for source, split, idx, path in samples(collections):
        if split != 'train' or source != 'synthetic':
            continue
        raw = collections[source][split]['label'][idx]
        label = json.loads(raw) if isinstance(raw, str) else raw
        items = {normalize(item['description']) for item in label['line_items']}
        boxes = json.loads(path.read_text())['boxes']
        inputs.append(features(boxes))
        targets.extend(normalize(b[4]) in items for b in boxes)
    print('GST training images', len(inputs), 'boxes', len(targets), 'positive', sum(targets), flush=True)
    if not 0 < sum(targets) < len(targets):
        raise ValueError('Missing training class')
    return np.vstack(inputs), np.array(targets)


def checkpoint(weights, name):
    path = DATA / f'{name}.npz'
    np.savez(path, *weights)
    return restore(name)


def restore(name):
    with np.load(DATA / f'{name}.npz', allow_pickle=False) as saved:
        return [saved[k] for k in saved.files]


def evaluate(collections, models):
    report = {}
    for source, split, idx, path in samples(collections):
        if split == 'train':
            continue
        row = collections[source][split].select_columns(
            ['ground_truth' if source == 'cord' else 'label'])[idx]
        pred = json.loads(path.read_text())
        for method, weights in models.items():
            output = dict(pred)
            if weights is not None:
                output['names'] = names(weights, pred['boxes'])
            counts = score(row, output, source == 'cord')
            for key in (source, 'overall'):
                stats = report.setdefault(key, {}).setdefault(method, Counter())
                stats.update({k: counts[k] for k in ('images', 'names_matched', 'predicted_names',
                                                       'labeled_names', 'item_count_correct')})
    for group in report.values():
        for stats in group.values():
            hits, total, predicted = (stats[k] for k in ('names_matched','labeled_names','predicted_names'))
            stats['precision'] = round(hits / predicted, 4) if predicted else None
            stats['recall'] = round(hits / total, 4)
            stats['f1'] = round(2 * hits / (total + predicted), 4)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evaluate-only', action='store_true')
    args = parser.parse_args()
    os.environ.update(HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    audit = json.loads((DATA / 'audit.json').read_text())
    if audit['invalid'] or audit['train_overlap']:
        raise RuntimeError('Resolve audit failures before training')
    exclude = {ref for pair in audit['duplicate_pairs'] for ref in pair}
    collections = load_receipts()
    if any(not path.exists() for _, _, _, path in samples(collections)):
        raise SystemExit('Complete cache_layout.py before running this experiment.')
    if args.evaluate_only:
        base, tuned = restore('cord-base'), restore('gst-tuned')
    else:
        rng = np.random.default_rng(42)
        x, y = cord_data(collections['cord']['train'], exclude)
        weights = initialize(x.shape[1], rng)
        fit(weights, x, y, rng, epochs=25, rate=.004)
        base = checkpoint(weights, 'cord-base')
        new_x, new_y = gst_data(collections)
        # Replay a small sample of old examples to limit forgetting.
        ids = rng.choice(len(y), len(new_y)//3, replace=False)
        fit(weights, np.vstack([new_x, x[ids]]), np.r_[new_y, y[ids]], rng, epochs=40, rate=.003)
        tuned = checkpoint(weights, 'gst-tuned')
    report = evaluate(collections, {'parser': None, 'base': base, 'tuned': tuned})
    (DATA / 'layout-results.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report['overall']))


if __name__ == '__main__':
    main()
