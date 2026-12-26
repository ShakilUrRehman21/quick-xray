"""Replay cached OCR through the live parser and compare optional review candidates."""
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict

from ml.evaluation.benchmark import money
from ml.evaluation.collect_independent import CACHE, ROOT
from ml.evaluation.multilingual import OUT, Vocabulary, load, predict, supplement, key, measure
from ml.prepare import load_receipts
from ml.evaluation.score_independent import annotations
from backend.receipt_ml.suggest import suggestions
from ml.training.train_context import metrics


def parse_cached():
    sys.path.insert(0, str(ROOT/'backend'))
    from parsers.common import build_parsed_order
    from parsers.hybrid import needs_items
    from validator import validate_order
    for text in json.load(sys.stdin):
        # The supported platform parsers share the same item extraction code.
        order = build_parsed_order('swiggy', 'TEST', '', text, [])
        validate_order(order)
        print(json.dumps(dict(names=[i.raw_name for i in order.line_items],
                              route=needs_items(order),
                              total=None if 'Printed grand total not found' in order.review_reasons
                              else order.grand_total)))


def main():
    os.environ.update(HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    data = list(annotations(load_receipts()))
    inputs = [json.loads((CACHE/(name+'.json')).read_text()) for _,name,_,_ in data]
    python = ROOT/'backend'/'.venv'/('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    parsed = subprocess.run([python,'-m','ml.evaluation.benchmark_hybrid','--parse'], cwd=ROOT, check=True, capture_output=True,
                            input=json.dumps([p['text'] for p in inputs]).encode())
    model = load(OUT / 'best.npz')
    vocab = Vocabulary(json.loads((OUT/'vocabulary.json').read_text()))
    cutoff = json.loads((OUT/'config.json').read_text())['cutoff']
    groups = defaultdict(lambda: defaultdict(Counter))
    for (source,_,labels,total), raw, line in zip(data, inputs, parsed.stdout.splitlines(), strict=True):
        current = json.loads(line)
        names = current['names']
        extra = []
        if current['route']:
            guessed = predict(model, vocab.repair(raw['boxes'], cutoff))
            candidates = supplement(guessed, raw['tess'], vocab, cutoff)
            text = raw['text']+'\n\n'+'\n'.join(' '.join(w[4] for w in r) for r in raw['tess'])
            extra = suggestions(candidates, names, text)
        group = 'layouts' if source in ('delivery','grocery') else 'public'
        for bucket in ([source,group] if source!='project' else [source]):
            stats = groups[bucket]
            stats['routing'].update(images=1, routed=int(current['route']), suggested=len(extra),
                                   priced=sum('quantity' in item for item in extra),
                                   labeled_totals=int(total is not None),
                                   correct_totals=int(total is not None and money(current['total'],False)==total))
            for method, outputs in [('previous',raw['names']), ('parser',names),
                                    ('with_suggestions',names+[item['raw_name'] for item in extra])]:
                stats[method].update(measure(Counter(map(key,labels)),outputs))
    report = {k:{method:metrics(v) if method!='routing' else dict(v)
                 for method,v in group.items()} for k,group in groups.items()}
    (OUT/'hybrid.json').write_text(json.dumps(report,indent=2))
    for name, group in report.items():
        print(name, group['routing'], [group[m]['f1'] for m in ('previous','parser','with_suggestions')])


if __name__ == '__main__':
    parse_cached() if '--parse' in sys.argv else main()
