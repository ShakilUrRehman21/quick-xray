"""Train multiple checkpoints, select by validation F1, and score frozen models."""
import argparse
from collections import Counter, defaultdict
import json
import os
import unicodedata
import numpy as np

from ml.evaluation.benchmark import normalize
from ml.training.cache_layout import samples
from backend.receipt_ml.context_model import load, predict, save, signals, train_text
from backend.receipt_ml.layout_model import features, fit
from ml.prepare import DATA, load_receipts
from backend.receipt_ml.repair import Vocabulary
from ml.training.train_context import MODEL, count, metrics, reference
from ml.training.train_layout import cord_data

OUT = DATA / 'rounds'
TARGET = .90


def datasets(collections, excluded, roles):
    previous = {path for *_, path in samples(collections, expanded=True)}
    documents = defaultdict(list)
    for source, split, idx, path in samples(collections, extended=True):
        if f'{source}/{split}/{idx}' in excluded:
            continue
        role = split
        if split == 'test' or split.startswith('evaluation_'):
            role = 'original' if path in previous else 'fresh'
        if role not in roles:
            continue
        field = 'ground_truth' if source == 'cord' else 'label'
        raw = collections[source][split][field][idx]
        boxes = json.loads(path.read_text())['boxes']
        documents[role].append((source, boxes, reference(source, raw)))
    return documents


def vocabulary(collections, excluded):
    labels = {}
    for source, key in [('cord', 'ground_truth'), ('synthetic', 'label')]:
        for i, raw in enumerate(collections[source]['train'][key]):
            if f'{source}/train/{i}' in excluded:
                continue
            parsed = json.loads(raw) if isinstance(raw, str) else raw
            if source == 'cord':
                items = parsed['gt_parse']['menu']
                items = items if isinstance(items, list) else [items]
                values = [item.get('nm', '') for item in items]
            else:
                values = [item['description'] for item in parsed['line_items']]
            for value in values:
                if isinstance(value, list):
                    value = ' '.join(value)
                if value:
                    labels.setdefault(normalize(value), value)
    return Vocabulary(labels)


def tune(layout, text, docs, vocab):
    best = None
    for cutoff in (1., .9, .8):
        inputs = []
        for _, raw, gold in docs:
            boxes = vocab.repair(raw, cutoff)
            inputs.append((boxes, signals(layout, text, boxes), gold))
        total = sum(gold.total() for _, _, gold in inputs)
        for blend in (.25, .5, .75, 1., 1.5, 2., 3., 4.):
            # Sweep thresholds once. Each labeled occurrence can match only once.
            ranked = sorted(((float(g + blend*t), i, normalize(box[-1]))
                             for i, (boxes, logits, _) in enumerate(inputs)
                             for box, (g, t) in zip(boxes, logits)), reverse=True)
            remaining = [gold.copy() for _, _, gold in inputs]
            hits = 0
            for proposed, (value, i, label) in enumerate(ranked, 1):
                if remaining[i][label]:
                    remaining[i][label] -= 1
                    hits += 1
                if proposed < len(ranked) and ranked[proposed][0] == value:
                    continue
                threshold = (value + ranked[proposed][0])/2 if proposed < len(ranked) else value
                key = (2*hits/(total+proposed), -proposed, cutoff, blend, threshold)
                if best is None or key > best:
                    best = key
    return best


def train(collections, excluded, docs, vocab):
    examples = []
    x, y = cord_data(collections['cord']['train'], excluded, separate=True, text_examples=examples)
    inputs, labels = [], []
    for _, raw, gold in docs['train']:
        boxes = vocab.repair(raw, .9)
        if not boxes:
            continue
        inputs.append(features(boxes))
        for box in boxes:
            target = normalize(box[-1]) in gold
            labels.append(target)
            examples.append((box[-1], target))
    print('Training images', len(inputs), 'boxes', len(labels), 'positives', sum(labels), flush=True)
    text = train_text(examples)
    best = -1.
    history = []
    for seed, ratio in [(42, .33), (123, 1.), (456, .1), (87, .6), (72, .05), (91, 1.5)]:
        rng = np.random.default_rng(seed)
        layout = load(MODEL)[0]
        replay = rng.choice(len(y), int(len(labels)*ratio), replace=False)
        train_x = np.vstack([*inputs, x[replay]])
        train_y = np.r_[labels, y[replay]]
        for step, rate in enumerate((.002, .001, .0005, .00025), start=1):
            fit(layout, train_x, train_y, rng, epochs=10, rate=rate)
            value, _, cutoff, blend, threshold = tune(layout, text, docs['validation'], vocab)
            record = dict(seed=seed, epochs=step*10, validation_f1=value,
                          cutoff=cutoff, blend=blend, threshold=threshold)
            print(record, flush=True)
            history.append(record)
            if value > best:
                best = value
                save(OUT / 'best.npz', (layout, text, blend, threshold))
                (OUT / 'config.json').write_text(json.dumps(record))
            if best >= TARGET:
                break
        if best >= TARGET:
            break
    (OUT / 'history.json').write_text(json.dumps(history, indent=2))
    (OUT / 'vocabulary.json').write_text(json.dumps(vocab.labels))


def evaluate(documents, vocab):
    cutoff = json.loads((OUT / 'config.json').read_text())['cutoff']
    old, new = load(MODEL), load(OUT / 'best.npz')
    results = {}
    for role in ('validation', 'original', 'fresh'):
        stats = defaultdict(lambda: defaultdict(Counter))
        for source, raw, gold in documents[role]:
            boxes = vocab.repair(raw, cutoff)
            candidates = [Counter(normalize(b[-1]) for b in vocab.repair(raw, cutoff_value))
                          for cutoff_value in (1., .9, .8)]
            possible = (gold & (candidates[0] | candidates[1] | candidates[2])).total()
            for method, pred in [('v2', predict(old, raw)), ('v3', predict(new, boxes))]:
                row = count(gold, pred, vocab.labels)
                for script in ('DEVANAGARI', 'KANNADA'):
                    row[script.lower() + '_labels'] = sum(
                        n for k, n in gold.items()
                        if any(unicodedata.name(ch, '').startswith(script) for ch in k))
                for key in (source, 'overall'):
                    stats[key][method].update(row)
            for key in (source, 'overall'):
                stats[key]['v3']['recoverable_across_cutoffs'] += possible
                for method, data in [('v2', raw), ('v3', boxes)]:
                    stats[key][method]['available'] += (gold & Counter(normalize(b[-1]) for b in data)).total()
        results[role] = {k: {m: metrics(s) for m, s in group.items()} for k, group in stats.items()}
        for group in results[role].values():
            for row in group.values():
                available = row['available']
                row['box_f1_ceiling'] = round(2*available / max(1, available + row['labeled']), 4)
        print(role, results[role]['overall'])
    (OUT / 'results.json').write_text(json.dumps(results, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--evaluate-only', action='store_true')
    mode.add_argument('--train-only', action='store_true')
    args = parser.parse_args()
    os.environ.update(HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    audit = json.loads((DATA / 'audit.json').read_text())
    if audit['invalid'] or audit['train_overlap']:
        raise RuntimeError('Resolve audit failures before training')
    excluded = {ref for pair in audit['duplicate_pairs'] for ref in pair}
    collections = load_receipts()
    OUT.mkdir(exist_ok=True)
    if not args.evaluate_only:
        training = datasets(collections, excluded, {'train', 'validation'})
        train(collections, excluded, training, vocabulary(collections, excluded))
    if not args.train_only:
        testing = datasets(collections, excluded, {'validation', 'original', 'fresh'})
        evaluate(testing, Vocabulary(json.loads((OUT / 'vocabulary.json').read_text())))


if __name__ == '__main__':
    main()
