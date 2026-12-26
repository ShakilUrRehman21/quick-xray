"""Collect new OCR outputs without changing the frozen models or original benchmark."""
import base64
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
from pathlib import Path
import random
import subprocess
import time

from PIL import Image
from ml.prepare import DATA, load_receipts
from ml.evaluation.tess_rows import recognize

ROOT = Path(__file__).resolve().parents[2]
CACHE = DATA / 'independent'
SPLITS = {'cord':'test','synthetic':'test','regional':'evaluation_train'}


def selection(collections):
    for source, split in SPLITS.items():
        indices = list(range(len(collections[source][split])))
        random.Random(42).shuffle(indices)
        # Earlier rounds used positions 0 through 23 from each seeded ordering.
        for idx in indices[24:40]:
            yield source, split, idx


def tess(content):
    start = time.monotonic()
    with Image.open(BytesIO(content)) as image:
        lines = recognize(image)
    return lines, time.monotonic()-start


def collect(jobs):
    CACHE.mkdir(exist_ok=True)
    python = ROOT / 'backend' / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    with subprocess.Popen([python, ROOT/'ml'/'ocr_worker.py', '--layout', '--limit-threads'],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc, ThreadPoolExecutor(1) as pool:
        for name, content in jobs:
            dest = CACHE / (name + '.json')
            if dest.exists():
                continue
            pending = pool.submit(tess, content)
            start = time.monotonic()
            proc.stdin.write(base64.b64encode(content) + b'\n')
            proc.stdin.flush()
            pred = json.loads(proc.stdout.readline())
            if 'error' in pred:
                raise RuntimeError(pred['error'])
            pred['rapid_seconds'] = time.monotonic()-start
            pred['tess'], pred['tess_seconds'] = pending.result()
            tmp = dest.with_suffix('.tmp')
            tmp.write_text(json.dumps(pred))
            tmp.replace(dest)
            print(name, round(time.monotonic()-start, 2), flush=True)
        proc.stdin.close()


def public_jobs():
    os.environ.update(HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    collections = load_receipts()
    from datasets import Image as HFImage
    rows = {src:collections[src][split].cast_column('image', HFImage(decode=False))
            for src,split in SPLITS.items()}
    for source,split,idx in selection(collections):
        name = f'{source}-{split}-{idx}'
        if (DATA/'layout-v1'/(name+'.json')).exists():
            raise ValueError('Previously used sample: ' + name)
        image = rows[source][idx]['image']
        yield name, image['bytes'] or Path(image['path']).read_bytes()


if __name__ == '__main__':
    collect(public_jobs())
