"""Learn character patterns and combine them with the receipt layout classifier."""
from zlib import crc32

import numpy as np

from .normalize import normalize
from .layout_model import features, forward

BUCKETS = 32768


def vectorize(strings):
    rows, cols, values = [], [], []
    for idx, text in enumerate(strings):
        token = '^' + normalize(text) + '$'
        grams = {crc32(token[j:j+n].encode()) % BUCKETS
                 for n in (2, 3, 4) for j in range(len(token)-n+1)}
        rows.extend([idx] * len(grams))
        cols.extend(sorted(grams))
        values.extend([len(grams)**-.5] * len(grams))
    return np.array(rows, dtype=int), np.array(cols, dtype=int), np.array(values)


def train_text(examples):
    # Sparse logistic regression. No list of product names at inference.
    strings, labels = zip(*examples)
    y = np.asarray(labels, dtype=float)
    rows, cols, values = vectorize(strings)
    weights = np.zeros(BUCKETS)
    scale = np.where(y, (1-y.mean())/y.mean(), 1.)
    accum = np.ones_like(weights)
    for _ in range(80):
        logits = np.bincount(rows, weights[cols]*values, minlength=len(y))
        error = (1 / (1 + np.exp(-np.clip(logits, -40, 40))) - y) * scale
        gradient = np.bincount(cols, error[rows]*values, minlength=BUCKETS) + .07*weights
        accum += gradient**2
        weights -= .8 * gradient / np.sqrt(accum)
    return weights


def signals(layout, text, boxes):
    if not boxes:
        return np.empty((0, 2))
    hidden, _ = forward(layout, features(boxes))
    geometry = hidden @ layout[2] + layout[3]
    rows, cols, values = vectorize([b[-1] for b in boxes])
    language = np.bincount(rows, text[cols]*values, minlength=len(boxes))
    return np.column_stack((geometry, language))


def select(boxes, scores, blend, threshold):
    logits = scores[:, 0] + blend*scores[:, 1]
    return [box[-1] for box, value in zip(boxes, logits) if value >= threshold]


def predict(model, boxes):
    layout, text, blend, threshold = model
    return select(boxes, signals(layout, text, boxes), blend, threshold)


def save(path, model):
    layout, text, blend, threshold = model
    np.savez_compressed(path, *layout, text=text, blend=blend, threshold=threshold)


def load(path):
    with np.load(path, allow_pickle=False) as checkpoint:
        return ([checkpoint[f'arr_{i}'] for i in range(4)], checkpoint['text'],
                float(checkpoint['blend']), float(checkpoint['threshold']))
