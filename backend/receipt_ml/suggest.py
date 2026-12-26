"""Offline review suggestions using a single cached model checkpoint."""
from collections import Counter, defaultdict
from decimal import Decimal
from functools import lru_cache
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageOps

from .context_model import load, predict
from .language import key, supplement
from .repair import Vocabulary
from .tesseract import recognize

MONEY = r'(?:\d{1,2}(?:,\d{2})+,\d{3}|\d{1,3}(?:,\d{3})+|\d{1,9})(?:\.\d{1,2})?'
QTY = r'\d{1,5}(?:\.\d{1,3})?'
TABLE = re.compile(
    rf'^(?:\d+[.)]?\s+)?(?P<name>.+?)\s+\d{{4,8}}\s+(?P<qty>{QTY})\s*'
    rf'[A-Za-z]{{1,10}}\s+(?P<rate>{MONEY})\s+(?P<amount>{MONEY})(?:\s|$)')
STACK = re.compile(rf'^(?P<qty>{QTY})\s*[A-Za-z]{{1,10}}\s*[xX\u00d7]\s*'
                   rf'(?P<rate>{MONEY})(?:\s+(?P<amount>{MONEY}))?$')
PRICE = re.compile(rf'^(.+?)\s+({MONEY})$')


def evidence(text):
    """Require a printed quantity, rate and matching line amount on the same item."""
    result = defaultdict(set)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    table = False
    for i, line in enumerate(lines):
        if re.search(r'\bHSN\b', line, re.I) and re.search(r'\b(?:qty|quantity)\b', line, re.I):
            table = True
            continue
        if re.match(r'(?:taxable value|subtotal|grand total|total)\b', line, re.I):
            table = False
        match = TABLE.match(line) if table else None
        if match:
            name, amount = match['name'], match['amount']
        else:
            match = STACK.fullmatch(line)
            if not match or not i:
                continue
            name, amount = lines[i-1], match['amount']
            if not amount:
                previous = PRICE.fullmatch(name)
                if not previous:
                    continue
                name, amount = previous.groups()
        qty = Decimal(match['qty'])
        rate = Decimal(match['rate'].replace(',', ''))
        total = Decimal(amount.replace(',', ''))
        if qty > 0 and rate > 0 and total > 0 and abs(qty * rate - total) <= Decimal('0.01'):
            result[key(name)].add((float(qty), float(total)))
    return result


def suggestions(names, existing, text):
    known = Counter(map(key, existing))
    prices = evidence(text)
    result = []
    for name in names:
        normalized = key(name)
        if not normalized or len(name) > 500 or not any(c.isalpha() for c in name):
            continue
        if known[normalized]:
            known[normalized] -= 1
            continue
        item = {'raw_name':name}
        if len(prices[normalized]) == 1:
            item['quantity'], item['total_price'] = next(iter(prices[normalized]))
        result.append(item)
        if len(result) >= 50:
            break
    return result


@lru_cache(maxsize=1)
def _checkpoint(folder: Path, revision: tuple[int, ...]):
    # The modification times invalidate cached weights after local retraining.
    model = load(folder / 'best.npz')
    vocab = Vocabulary(json.loads((folder/'vocabulary.json').read_text()))
    cutoff = json.loads((folder/'config.json').read_text())['cutoff']
    return model, vocab, cutoff


def infer(payload, content, data_dir: Path):
    folder = data_dir / 'rounds'
    revision = tuple((folder / filename).stat().st_mtime_ns
                     for filename in ('best.npz', 'vocabulary.json', 'config.json'))
    model, vocab, cutoff = _checkpoint(folder, revision)
    try:
        return _infer(payload, content, data_dir, model, vocab, cutoff)
    finally:
        # Only model assets should survive between receipts.
        vocab.nearest.cache_clear()


def _infer(payload, content, data_dir, model, vocab, cutoff):
    names = predict(model, vocab.repair(payload['boxes'], cutoff))
    text = payload['text']
    if content:
        try:
            with Image.open(BytesIO(content)) as image:
                rows = recognize(ImageOps.exif_transpose(image), data_dir)
        except (OSError, RuntimeError, subprocess.SubprocessError):
            pass  # Local model still works without Tesseract.
        else:
            names = supplement(names, rows, vocab, cutoff)
            text += '\n\n' + '\n'.join(' '.join(w[4] for w in row) for row in rows)
    return suggestions(names, payload['existing'], text)
