"""Training-only lexicon for conservative OCR repairs before layout classification."""
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import lru_cache
import re
import statistics

from .normalize import normalize


def grams(s):
    return {s[i:i+2] for i in range(len(s)-1)}


def compatible_numbers(key, name):
    if re.findall(r'\d+', name) == re.findall(r'\d+', key):
        return True
    # Permit a single lookalike in place of a digit, never change a printed digit.
    if len(key) != len(name):
        return False
    changed = [(a,b) for a,b in zip(key,name) if a != b]
    return len(changed) == 1 and changed[0] in {
        ('s','5'), ('o','0'), ('l','1'), ('i','1'), ('z','2'), ('b','8')
    }


class Vocabulary:
    def __init__(self, labels):
        self.labels = labels
        self.index = defaultdict(list)
        for name in labels:
            for gram in grams(name):
                self.index[gram].append(name)

    @lru_cache(maxsize=20000)
    def nearest(self, key):
        if key in self.labels:
            return key, 1.
        if len(key) < 5 or sum(c.isalpha() for c in key) < 4:
            return key, 0.
        counts = Counter(n for g in sorted(grams(key)) for n in self.index.get(g, ()))
        candidates = [(SequenceMatcher(None, key, n, autojunk=False).ratio(), n)
                      for n, _ in counts.most_common(8)
                      if abs(len(n)-len(key)) <= max(2, len(key)//4)
                      and compatible_numbers(key, n)]
        candidates.sort(reverse=True)
        if not candidates or (len(candidates) > 1 and candidates[0][0]-candidates[1][0] < .04):
            return key, 0.
        score, name = candidates[0]
        return name, score

    def clean(self, raw, cutoff):
        key = normalize(raw)
        if key in self.labels:
            return raw
        # Preserve leading sizes, strip likely counts and multiplication signs.
        stripped = re.sub(r'^\s*\d{1,2}(?:\s*[xX×]\s*|\s+)(?=[^\W\d_])', '', raw)
        if re.match(r'(?i)^\s*\d+\s*(kg|ml|mg|g|l|oz|pcs?)\b', raw):
            stripped = raw
        stripped = re.sub(r'\s+[xX\u00d7]\s*\d{1,2}\s*$', '', stripped)
        compact = re.sub(r'^\d{1,2}(?=[A-Z])', '', stripped)
        if normalize(compact) in self.labels:
            stripped = compact
        candidate, similarity = self.nearest(normalize(stripped))
        if similarity >= cutoff:
            return self.labels[candidate]
        return stripped

    def repair(self, boxes, cutoff):
        if not boxes:
            return []
        h = max(1, statistics.median(b[3]-b[1] for b in boxes))
        result, used = [], set()
        for i, (x, y, r, b, token) in enumerate(boxes):
            if i in used:
                continue
            value = self.clean(token, cutoff)
            # Only join adjacent fragments with strong training evidence.
            if normalize(value) not in self.labels and any(c.isalpha() for c in value):
                for j in range(i+1, min(i+18, len(boxes))):
                    u, v, right, bottom, other = boxes[j]
                    same_line = abs(y-v) < .6*h and -.2*h < u-r < 2*h
                    wrapped = .6*h < v-y < 1.9*h and abs(x-u) < 3*h
                    if j in used or not (same_line or wrapped) or not any(c.isalpha() for c in other):
                        continue
                    joined, confidence = self.nearest(normalize(value+other))
                    if confidence >= max(.88, cutoff):
                        value = self.labels[joined]
                        r, b = max(r, right), max(b, bottom)
                        used.add(j)
                        break
            result.append([x, y, r, b, value])
        return result
