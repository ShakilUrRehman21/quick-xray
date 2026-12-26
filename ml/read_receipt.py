"""Run the experimental product name extractor locally without importing a receipt."""
import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageOps

from ml.evaluation.multilingual import OUT, Vocabulary, load, predict, supplement
from ml.evaluation.tess_rows import recognize


def extract(path):
    root = Path(__file__).resolve().parents[1]
    python = root / 'backend' / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    worker = [python, root / 'ml' / 'ocr_worker.py', '--layout', '--limit-threads']
    with path.open('rb') as stream:
        content = stream.read(25 * 1024 * 1024 + 1)
    if len(content) > 25 * 1024 * 1024:
        raise ValueError('Image exceeds 25 MiB')
    result = subprocess.run(worker, input=base64.b64encode(content) + b'\n',
                            stdout=subprocess.PIPE, check=True, timeout=180)
    raw = json.loads(result.stdout)
    if 'error' in raw:
        raise ValueError(raw['error'])
    model = load(OUT / 'best.npz')
    vocab = Vocabulary(json.loads((OUT / 'vocabulary.json').read_text()))
    cutoff = json.loads((OUT / 'config.json').read_text())['cutoff']
    names = predict(model, vocab.repair(raw['boxes'], cutoff))
    with Image.open(path) as image:
        rows = recognize(ImageOps.exif_transpose(image))
    combined = supplement(names, rows, vocab, cutoff)
    return {'v3_names': names, 'additional_candidates': combined[len(names):], 'review_required': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(extract(args.image), ensure_ascii=False, indent=2))
