"""Cache offline multilingual Tesseract rows for public evaluation images."""
import os
import json
from backend.receipt_ml.tesseract import recognize as _recognize
from ml.training.cache_layout import samples
from ml.prepare import DATA, load_receipts

CACHE = DATA / 'tess-rows'


def recognize(image):
    return _recognize(image, DATA, timeout=90)


def main():
    os.environ.update(HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    collections = load_receipts()
    CACHE.mkdir(exist_ok=True)
    jobs = [r for r in samples(collections, extended=True) if r[1] not in ('train','validation')]
    jobs += list(samples(collections, holdout=True)) + list(samples(collections, reserve=True))
    for source, split, idx, path in jobs:
        dest = CACHE / path.name
        if dest.exists():
            continue
        lines = recognize(collections[source][split][idx]['image'])
        temp = dest.with_suffix(f'.{os.getpid()}.tmp')
        temp.write_text(json.dumps(lines))
        temp.replace(dest)
        print(dest.name, len(lines), flush=True)


if __name__ == '__main__':
    main()
