"""Offline v2 experiment. Select the blend on validation, then score frozen models."""
import argparse
from collections import Counter, defaultdict
import json
import os

import numpy as np

from ml.evaluation.benchmark import normalize
from ml.training.cache_layout import samples
from backend.receipt_ml.context_model import load, predict, save, select, signals, train_text
from backend.receipt_ml.layout_model import features, fit, initialize, names
from ml.prepare import DATA, load_receipts
from ml.training.train_layout import cord_data, restore

MODEL = DATA / 'context-v2.npz'


def reference(source, raw):
    label = json.loads(raw) if isinstance(raw, str) else raw
    if source == 'cord':
        items = label['gt_parse']['menu']
        if isinstance(items, dict):
            items = [items]
        values = [i.get('nm') or '' for i in items]
    else:
        values = [i['description'] for i in label['line_items']]
    # A wrapped CORD description can be a list of text fragments.
    strings = (' '.join(v) if isinstance(v, list) else v for v in values)
    return Counter(filter(None, map(normalize, strings)))


def documents(collections, role, exclude):
    for source, split, idx, path in samples(collections, expanded=True):
        actual = 'test' if split.startswith('evaluation_') else split
        if role != actual or f'{source}/{split}/{idx}' in exclude:
            continue
        field = 'ground_truth' if source == 'cord' else 'label'
        raw = collections[source][split][field][idx]
        yield source, json.loads(path.read_text())['boxes'], reference(source, raw)


def count(gold, proposed, seen):
    found = Counter(map(normalize, proposed))
    matches = gold & found
    return Counter(images=1, matched=matches.total(), predicted=found.total(),
                   labeled=gold.total(), count_correct=int(found.total() == gold.total()),
                   exact_receipts=int(found == gold),
                   unseen=sum(v for k, v in gold.items() if k not in seen),
                   unseen_hits=sum(v for k, v in matches.items() if k not in seen))


def f1(stats):
    return 2 * stats['matched'] / max(1, stats['predicted'] + stats['labeled'])


def metrics(stats):
    return dict(stats, precision=round(stats['matched']/max(1, stats['predicted']), 4),
                recall=round(stats['matched']/max(1, stats['labeled']), 4),
                f1=round(f1(stats), 4))


def calibrate(layout, text, validation):
    data = [(boxes, gold, signals(layout, text, boxes)) for _, boxes, gold in validation]
    candidates = []
    for blend in (0., .5, 1., 2., 4.):
        for threshold in (-2., -1., 0., 1., 2., 3.):
            stats = Counter()
            for boxes, gold, scores in data:
                stats.update(count(gold, select(boxes, scores, blend, threshold), set()))
            candidates.append((f1(stats), -stats['predicted'], blend, threshold))
    best, _, blend, threshold = max(candidates)
    print('Validation F1', round(best, 4), 'blend', blend, 'threshold', threshold)
    return layout, text, blend, threshold


def train(collections, exclude, training, validation):
    rng = np.random.default_rng(42)
    examples = []
    x, y = cord_data(collections['cord']['train'], exclude, separate=True, text_examples=examples)
    layout = initialize(x.shape[1], rng)
    fit(layout, x, y, rng, epochs=25, rate=.004)
    inputs, targets = [], []
    for _, boxes, gold in training:
        inputs.append(features(boxes))
        for box in boxes:
            positive = normalize(box[-1]) in gold
            targets.append(positive)
            examples.append((box[-1], positive))
    print('Adaptation images', len(inputs), 'boxes', len(targets), 'positive', sum(targets))
    replay = rng.choice(len(y), len(targets)//3, replace=False)
    fit(layout, np.vstack([*inputs, x[replay]]), np.r_[targets, y[replay]],
        rng, epochs=40, rate=.003)
    text = train_text(examples)
    save(MODEL, calibrate(layout, text, validation))


def evaluate(model, previous, docs, seen):
    totals = defaultdict(lambda: defaultdict(Counter))
    for source, boxes, gold in docs:
        for method, proposed in [('v1', names(previous, boxes)), ('v2', predict(model, boxes))]:
            stats = count(gold, proposed, seen)
            for key in (source, 'overall'):
                totals[key][method].update(stats)
    return {key: {method: metrics(stats) for method, stats in group.items()}
            for key, group in totals.items()}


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
    if any(not p.exists() for _, _, _, p in samples(collections, expanded=True)):
        raise SystemExit('Run cache_layout.py --expanded first')
    training = list(documents(collections, 'train', exclude))
    validation = list(documents(collections, 'validation', exclude))
    seen = {n for _, _, gold in training for n in gold}
    for i, raw in enumerate(collections['cord']['train']['ground_truth']):
        if f'cord/train/{i}' not in exclude:
            seen.update(reference('cord', raw))
    if not args.evaluate_only:
        train(collections, exclude, training, validation)
    model = load(MODEL)
    prev = restore('gst-tuned')
    results = {'validation': evaluate(model, prev, validation, seen),
               'test': evaluate(model, prev, documents(collections, 'test', exclude), seen)}
    (DATA / 'context-results.json').write_text(json.dumps(results, indent=2))
    print(results['test']['overall'])


if __name__ == '__main__':
    main()
