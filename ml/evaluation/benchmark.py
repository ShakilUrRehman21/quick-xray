"""Offline held-out image benchmark. Only numeric results are saved."""
import argparse
import base64
from collections import Counter
from decimal import Decimal
import json
import os
from pathlib import Path
import random
import re
import subprocess
import time

from backend.receipt_ml.normalize import normalize
from ml.prepare import DATA, load_receipts


def money(value, cord):
    if value is None or value == "":
        return None
    s = re.sub(r'^Rp\.?\s*', '', str(value).strip(), flags=re.I)
    if cord:
        s = re.sub(r'[.,]00$', '', s).replace('.', '')
    s = s.replace(',', '')
    return Decimal(s) if re.fullmatch(r'\d+(?:\.\d+)?', s) else None


def score(row, pred, cord):
    label = row['ground_truth' if cord else 'label']
    if isinstance(label, str):
        label = json.loads(label)
    if cord:
        data = label['gt_parse']
        items = data['menu']
        if isinstance(items, dict):
            items = [items]
        total = (data.get('total') or {}).get('total_price')
    else:
        items = label['line_items']
        total = label['totals']['grand_total']
    expected = money(total, cord)
    if total is not None and total != "" and expected is None:
        raise ValueError("Unsupported labeled amount")
    names = Counter(normalize(item.get('nm' if cord else 'description') or '') for item in items)
    names.pop('', None)
    text = pred.get('text', '')
    found = Counter(map(normalize, pred.get('names', [])))
    plain = normalize(text)
    stats = Counter(images=1, errors=int('error' in pred), text_read=int(bool(plain)),
                    platform_matches=int(pred.get('recognized', False)),
                    labeled_names=sum(names.values()), predicted_names=sum(found.values()),
                    names_in_text=sum(min(count, plain.count(n)) for n, count in names.items()),
                    names_matched=sum((names & found).values()),
                    item_count_correct=int(sum(found.values()) == len(items)))
    if expected is not None:
        stats.update(labeled_totals=1, total_correct=int(money(pred.get('total'), False) == expected))
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, help='sample at most this many rows per source')
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error('limit must be positive')
    os.environ.update(HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    collections = load_receipts()
    from datasets import Image
    root = Path(__file__).resolve().parents[2]
    python = root / 'backend' / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    report = {}
    output = DATA / ('benchmark.json' if not args.limit else f'benchmark-{args.limit}.json')
    start = time.monotonic()
    with subprocess.Popen([python, root / 'ml' / 'ocr_worker.py'], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        for source, groups in collections.items():
            for split, rows in groups.items():
                if split != 'test' and not split.startswith('evaluation_'):
                    continue
                rows = rows.cast_column('image', Image(decode=False))
                indices = list(range(len(rows)))
                random.Random(42).shuffle(indices)
                key = f'{source}/{split}'
                stats = report[key] = Counter()
                for idx in indices[:args.limit]:
                    row = rows[idx]
                    content = row['image']['bytes'] or Path(row['image']['path']).read_bytes()
                    proc.stdin.write(base64.b64encode(content) + b'\n')
                    proc.stdin.flush()
                    pred = json.loads(proc.stdout.readline())
                    if 'error' in pred:
                        print(key, idx, pred['error'], flush=True)
                    stats.update(score(row, pred, source == 'cord'))
                    if stats['images'] % 5 == 0 or stats['images'] == 1:
                        print(key, stats['images'], round(time.monotonic()-start, 1), flush=True)
                print(key, dict(stats), flush=True)
        proc.stdin.close()
    output.write_text(json.dumps(report, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
