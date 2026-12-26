from collections import Counter
import re
import unicodedata

INDIC = re.compile(r'[\u0900-\u097f\u0c80-\u0cff]')
CODE = re.compile(r'[0-9]{4,8}')
SERIAL = re.compile(r'^\s*\d{1,3}[.)|: -]+')
QTY_RATE = re.compile(r'\d+\s*\w+\s*[xX\u00d7]\s*[\d,.]+')


def key(name):
    # Keep vowel signs and viramas when comparing Indic script.
    text = unicodedata.normalize('NFC', name.casefold())
    return ''.join(c for c in text if c.isalnum() or unicodedata.category(c).startswith('M'))


def descriptions(lines):
    """Find descriptions before commodity codes or above quantity/rate rows."""
    texts = [' '.join(w[4] for w in line) for line in lines]
    for i, line in enumerate(lines):
        candidate = ''
        for j, word in enumerate(line):
            if j and CODE.fullmatch(word[4].strip('|()')) and sum(
                any(c.isdigit() for c in w[4]) for w in line[j+1:]
            ) >= 2:
                candidate = ' '.join(w[4] for w in line[:j])
                break
        if not candidate and i+1 < len(lines) and QTY_RATE.search(texts[i+1]):
            candidate = texts[i]
        candidate = SERIAL.sub('', candidate).strip(' |.')
        if sum(c.isalpha() for c in candidate) >= 3 and ':' not in candidate:
            yield candidate


def supplement(previous, lines, vocabulary, cutoff):
    """Require regional text or corroboration from the training vocabulary."""
    existing = Counter(map(key, previous))
    result = list(previous)
    for token in descriptions(lines):
        if INDIC.search(token):
            # A stray non-Latin glyph in a Latin row is weak evidence for a
            # second product. Count letters only, ignoring digits and marks.
            letters = [c for c in token if c.isalpha()]
            local = sum(bool(INDIC.match(c)) for c in letters)
            if local < 3 or local * 2 < len(letters):
                continue
        else:
            token = vocabulary.clean(token, cutoff)
            if key(token) not in vocabulary.labels:
                continue
        k = key(token)
        if existing[k]:
            existing[k] -= 1
        else:
            result.append(token)
    return result
