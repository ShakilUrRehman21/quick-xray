"""Paired offline benchmark. The inference steps never receive the labels."""
from collections import Counter, defaultdict
import json
import os
import numpy as np

from ml.evaluation.benchmark import money
from ml.evaluation.collect_independent import CACHE, selection
from ml.evaluation.multilingual import OUT, Vocabulary, load, predict, supplement, key, measure
from ml.prepare import load_receipts
from ml.evaluation.receipt_suites import cases
from ml.training.train_context import metrics

METHODS = ('parser', 'v3', 'multilingual', 'fallback')
PROJECT = {'01_blinkit_receipt':101, '02_zepto_receipt':103, '03_instamart_review':85}


def annotations(collections):
    for source,split,idx in selection(collections):
        field = 'ground_truth' if source == 'cord' else 'label'
        raw = collections[source][split][field][idx]
        data = json.loads(raw) if isinstance(raw, str) else raw
        if source == 'cord':
            data = data['gt_parse']
            items = data['menu']
            if isinstance(items, dict):
                items = [items]
            values = [item.get('nm') or '' for item in items]
            names = [' '.join(n) if isinstance(n, list) else n for n in values]
            total = (data.get('total') or {}).get('total_price')
        else:
            names = [item['description'] for item in data['line_items']]
            total = data['totals']['grand_total']
        expected = money(total, source == 'cord')
        if total and expected is None:
            raise ValueError('Invalid reference total')
        yield source, f'{source}-{split}-{idx}', names, expected
    for source,i,items,_,_,total in cases():
        yield source, f'{source}-{i}', [item[0] for item in items], total
    for name, total in PROJECT.items():
        if (CACHE/(name+'.json')).exists():
            yield 'project', name, ['Amul Taaza Milk 500 ml','Tata Salt 1 kg'], total


def compare(pred, model, vocab, cutoff):
    baseline = predict(model, vocab.repair(pred['boxes'], cutoff))
    multi = supplement(baseline, pred['tess'], vocab, cutoff)
    return {'parser':pred['names'], 'v3':baseline, 'multilingual':multi,
            'fallback':pred['names'] or multi}


def record(pred, results, names, total, vocab):
    gold = Counter(filter(None, map(key, names)))
    unseen = Counter({n: c for n, c in gold.items() if n not in vocab.labels})
    result = dict(total_labeled=int(total is not None),
                  total_correct=int(total is not None and money(pred['total'],False)==total))
    for method, items in results.items():
        stats = measure(gold, items)
        stats['unseen'] = unseen.total()
        stats['unseen_hits'] = (unseen & Counter(map(key,items))).total()
        result[method] = stats
    return result


def summarize(rows):
    # Resample whole receipts, keeping both systems on the same draws.
    indices = np.random.default_rng(42).integers(len(rows), size=(5000, len(rows)))
    scores = {}
    group = dict(images=len(rows), total_labeled=sum(r['total_labeled'] for r in rows),
                 total_correct=sum(r['total_correct'] for r in rows))
    for method in METHODS:
        counts = Counter()
        for row in rows:
            counts.update(row[method])
        stats = metrics(counts)
        if not counts['predicted']:
            stats['precision'] = None
        values = np.array([[r[method][f] for f in ('matched','predicted','labeled')] for r in rows])
        hits, proposed, gold = values[indices].sum(axis=1).T
        scores[method] = 2*hits/np.maximum(1, proposed + gold)
        stats['f1_ci95'] = np.quantile(scores[method], [.025,.975]).round(4).tolist()
        group[method] = stats
    diff = scores['multilingual']-scores['v3']
    group['paired_f1_delta_ci95'] = np.quantile(diff,[.025,.975]).round(4).tolist()
    return group


def main():
    os.environ.update(HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    collections = load_receipts()
    model = load(OUT / 'best.npz')
    vocab = Vocabulary(json.loads((OUT/'vocabulary.json').read_text()))
    cutoff = json.loads((OUT/'config.json').read_text())['cutoff']
    groups = defaultdict(list)
    for source,name,labels,total in annotations(collections):
        pred = json.loads((CACHE/(name+'.json')).read_text())
        result = record(pred, compare(pred,model,vocab,cutoff), labels, total, vocab)
        groups[source].append(result)
        if source != 'project':
            category = 'new_layouts' if source in ('delivery','grocery') else 'public'
            groups[category].append(result)
    report = {name:summarize(rows) for name,rows in groups.items()}
    (OUT/'independent.json').write_text(json.dumps(report,indent=2))
    for k,g in report.items():
        print(k,g['images'],[g[m]['f1'] for m in METHODS],g['multilingual']['exact_receipts'],
              g['total_correct'],g['total_labeled'])


if __name__ == '__main__':
    main()
