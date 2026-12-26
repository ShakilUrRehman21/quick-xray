"""Score saved upload responses independently of any parser or model predictions."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import unicodedata

DATA = Path(__file__).resolve().parents[1]/'data'/'platform'
FEES = ('handling_fee','delivery_fee','surge_fee','tax','discount')


def key(text):
    return ''.join(c for c in unicodedata.normalize('NFC', text.casefold())
                   if c.isalnum() or unicodedata.category(c).startswith('M'))


def score(result):
    case = result['case']
    order = result['order'] or {}
    target = Counter((key(n),q,t) for n,q,t in case['items'])
    got = Counter((key(item['raw_name']),item['quantity'],item['total_price'])
                  for item in order.get('line_items',[]))
    if case['date']:
        valid_date = not order.get('receipt_month_day') and order.get('order_date','')[:10] == case['date']
    elif case.get('month_day'):
        valid_date = (order.get('receipt_month_day') == case['month_day']
                      and 'Receipt year missing' in order.get('review_reasons', []))
    else:
        valid_date = 'Receipt date not found' in order.get('review_reasons', [])
    checks = dict(auto=result['automatic'], items=got==target,
                  fees=all(order.get(f)==a for f,a in zip(FEES,case['fees'],strict=True)),
                  subtotal=order.get('subtotal')==sum(t for _,_,t in case['items']),
                  total=order.get('grand_total')==case['total'],
                  id=order.get('receipt_number')==case['receipt'], date=valid_date,
                  review=order.get('needs_review')==case['review'])
    return dict(**checks, complete=all(checks.values()), matches=(target & got).total(),
                predicted=got.total(), expected=target.total(),
                incorrect_approved=order.get('needs_review') is False and not all(checks.values()))


def aggregate(records):
    totals = Counter()
    for result in records:
        totals.update({key: int(value) for key, value in score(result).items()})
    totals['n'] = len(records)
    totals['f1'] = 2*totals['matches'] / (totals['predicted']+totals['expected'])
    totals['median_seconds'] = median(r['seconds'] for r in records)
    return totals


def report(records):
    groups = ['Blinkit','Zepto','Instamart','Swiggy Food']
    lines = ['# Supported receipt upload benchmark','',
             f'The {len(records)} cases are fictional or reconstructed. No original customer screenshots were tested. Each file was posted to /upload using FastAPI TestClient and an isolated in-memory DuckDB ledger. The first attempt used no platform hint. A 422 triggers a manual retry, which does not earn automatic detection credit.',
             '', '## Receipt-level checks','',
             '| Receipt type | Files | Auto | Exact items | Fees | Subtotal | Total | ID | Date | Review | All | Item F1 |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    summary = {}
    for group in groups + ['Overall']:
        rows = [r for r in records if group=='Overall' or r['case']['service']==group]
        s = summary[group] = aggregate(rows)
        cells = [str(s[k]) for k in ('n','auto','items','fees','subtotal','total','id','date','review','complete')]
        lines.append('| '+group+' | '+' | '.join(cells)+f" | {s['f1']:.1%} |")
    lines += ['', 'Instamart and Swiggy Food share the Swiggy backend label. They are grouped by the source layout. The API does not classify them separately.',
              '', 'Exact items require matching normalized product names, quantities and line totals, preserving duplicates. Name comparison ignores case, punctuation and spacing. Fees require all five charge and discount fields to match. Yearless receipts must preserve the correct month and day and request the year. A complete receipt passes every column. Suggestions receive no automatic extraction credit.',
              '', '## Scope and limitations','',
              'The nine project fixtures include four text PDFs, two scanned PDFs and three images. The 24 stress tests use six synthetic variants per layout, including JPEG, PNG, WebP, reduced resolution, tilt, discounts, distance text and free delivery. Eight additional grocery cases test decimal prices and different quantities across two layouts. Two images re-render the transcribed Swiggy bills with new IDs and without personal details. The cases share templates and products. These results cannot estimate accuracy on real-world uploads.',
              '', 'The expected review set consists of six deliberate mismatches and two bills with missing years. Extra reviews count as differences even when OCR confidence warnings are reasonable.',
              '', f"Incorrect releases without review: {summary['Overall']['incorrect_approved']}.",
              '', '## Exceptions','']
    for r in records:
        stats=score(r)
        if not stats['complete']:
            failed=', '.join(k for k in ('auto','items','fees','subtotal','total','id','date','review') if not stats[k])
            reasons=' / '.join((r['order'] or {}).get('review_reasons',[]))
            lines.append(f"- {r['case']['service']} {r['case']['receipt']} — {failed}. {reasons}")
    if lines[-1]=='':
        lines.append('All checks passed.')
    lines += ['', '## Reproduce', '', 'Run from the repository root on Windows with the backend environment, the bundled test receipts in fixtures and the local OCR packages installed.', '', '    backend/.venv/Scripts/python.exe -m ml.evaluation.benchmark_platforms', '    backend/.venv/Scripts/python.exe -m ml.evaluation.score_platforms']
    (DATA/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    (DATA/'summary.json').write_text(json.dumps(summary,indent=2))
    print('\n'.join(lines))


if __name__ == '__main__':
    records = [json.loads(p.read_text()) for p in sorted(DATA.glob('*.json')) if p.name!='summary.json']
    sources = Counter(r['case']['source'] for r in records)
    if (sources != Counter(project=9, generated=24, replay=2, grocery=8)
            or len({r['case']['receipt'] for r in records}) != len(records)):
        raise ValueError('Run the complete upload benchmark first')
    report(records)
