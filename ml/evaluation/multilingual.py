"""Supplement V3 with offline OCR of multilingual invoice rows."""
from collections import Counter, defaultdict
import json
import os

from ml.training.cache_layout import samples
from backend.receipt_ml.context_model import load, predict
from ml.prepare import load_receipts
from backend.receipt_ml.repair import Vocabulary
from ml.evaluation.tess_rows import CACHE
from ml.training.train_context import metrics, reference
from ml.training.train_rounds import OUT

from backend.receipt_ml.language import INDIC, key, descriptions, supplement


def measure(gold, output):
    found = Counter(map(key, output))
    matches = gold & found
    return Counter(images=1, matched=matches.total(), predicted=found.total(),
                   labeled=gold.total(), exact_receipts=int(gold == found),
                   indic_total=sum(v for k, v in gold.items() if INDIC.search(k)),
                   indic_hits=sum(v for k, v in matches.items() if INDIC.search(k)))


def evaluate(collections, jobs, model, vocab, cutoff):
    groups = defaultdict(lambda: defaultdict(Counter))
    for source, split, idx, path in jobs:
        raw = json.loads(path.read_text())['boxes']
        lines = json.loads((CACHE / path.name).read_text())
        previous = predict(model, vocab.repair(raw, cutoff))
        combined = supplement(previous, lines, vocab, cutoff)
        if source == 'cord':
            gold = reference(source, collections[source][split]['ground_truth'][idx])
        else:
            raw_label = collections[source][split]['label'][idx]
            label = json.loads(raw_label) if isinstance(raw_label, str) else raw_label
            gold = Counter(key(item['description']) for item in label['line_items'])
        for method, output in [('v3', previous), ('multilingual', combined)]:
            stats = measure(gold, output)
            groups[source][method].update(stats)
            groups['overall'][method].update(stats)
    return {src: {m: metrics(s) for m,s in methods.items()} for src, methods in groups.items()}


def main():
    os.environ.update(HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    collections = load_receipts()
    model = load(OUT / 'best.npz')
    vocab = Vocabulary(json.loads((OUT / 'vocabulary.json').read_text()))
    cutoff = json.loads((OUT / 'config.json').read_text())['cutoff']
    old = {p for *_,p in samples(collections, expanded=True)}
    groups = defaultdict(list)
    for job in samples(collections, extended=True):
        if job[1] not in ('train','validation'):
            groups['original' if job[-1] in old else 'second'].append(job)
    groups['holdout'] = list(samples(collections, holdout=True))
    groups['reserve'] = list(samples(collections, reserve=True))
    report = {}
    for name, jobs in groups.items():
        report[name] = evaluate(collections, jobs, model, vocab, cutoff)
        print(name, report[name]['overall'], flush=True)
    combined = {}
    for method in ('v3', 'multilingual'):
        totals = Counter()
        for group in report.values():
            totals.update({k: v for k, v in group['overall'][method].items()
                           if isinstance(v, int)})
        combined[method] = metrics(totals)
    report['combined'] = {'overall': combined}
    print('combined', combined)
    (OUT / 'multilingual.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
