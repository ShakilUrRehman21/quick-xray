"""Cache public dataset predictions for repeatable offline model experiments."""
import argparse
import base64
import json
import os
from pathlib import Path
import random
import subprocess

from ml.prepare import DATA, load_receipts

CACHE = DATA / 'layout-v1'


def samples(collections, expanded=False, extended=False, holdout=False, reserve=False):
    for source, groups in collections.items():
        for split, rows in groups.items():
            if holdout or reserve:
                if split != 'test' and not split.startswith('evaluation_'):
                    continue
                limit = 24 if reserve else 22
            elif extended and split == 'train' and source in ('synthetic', 'cord'):
                limit = 70 if source == 'synthetic' else 42
            elif extended and split == 'validation' and source in ('synthetic', 'cord'):
                limit = 16
            elif extended and (split == 'test' or split.startswith('evaluation_')):
                limit = 16
            elif expanded and split == 'validation' and source in ('synthetic', 'cord'):
                limit = 8
            elif expanded and split == 'train' and source in ('synthetic', 'cord'):
                limit = 50 if source == 'synthetic' else 12
            elif source == 'synthetic' and split == 'train':
                limit = 20
            elif split == 'test' or split.startswith('evaluation_'):
                limit = 10
            else:
                continue
            indices = list(range(len(rows)))
            random.Random(42).shuffle(indices)
            start = 22 if reserve else 16 if holdout else 0
            for idx in indices[start:limit]:
                yield source, split, idx, CACHE / f'{source}-{split}-{idx}.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expanded', action='store_true')
    parser.add_argument('--extended', action='store_true')
    parser.add_argument('--holdout', action='store_true')
    parser.add_argument('--reserve', action='store_true')
    args = parser.parse_args()
    os.environ.update(HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    collections = load_receipts()
    from datasets import Image
    CACHE.mkdir(exist_ok=True)
    root = Path(__file__).resolve().parents[2]
    python = root / 'backend' / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    rows = {(s,k): r.cast_column('image', Image(decode=False)) for s,g in collections.items()
            for k,r in g.items()}
    with subprocess.Popen([python, root / 'ml' / 'ocr_worker.py', '--layout', '--limit-threads'],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for source, split, idx, path in samples(collections, args.expanded, args.extended, args.holdout, args.reserve):
            if path.exists():
                continue
            image = rows[source, split][idx]['image']
            content = image['bytes'] or Path(image['path']).read_bytes()
            proc.stdin.write(base64.b64encode(content) + b'\n')
            proc.stdin.flush()
            result = json.loads(proc.stdout.readline())
            if 'error' in result:
                raise RuntimeError(result['error'])
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps(result), encoding='utf8')
            temp.replace(path)
            print(path.name, len(result['boxes']), flush=True)
        proc.stdin.close()


if __name__ == '__main__':
    main()
