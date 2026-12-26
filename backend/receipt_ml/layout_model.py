"""Small CPU-only neural classifier for product-name boxes. No vendor vocabulary."""
import numpy as np


def features(boxes):
    coords = np.array([box[:4] for box in boxes], dtype=float)
    left, top, right, bottom = coords.T
    x, y = (left + right) / 2, (top + bottom) / 2
    h = max(1., np.median(bottom - top))
    width = max(1., right.max() - left.min())
    height = max(1., bottom.max() - top.min())
    strings = [b[4].strip() for b in boxes]
    numeric = np.array([sum(c.isdigit() for c in s) > len(s) / 2 for s in strings])
    result = []
    for i, s in enumerate(strings):
        size = max(1, len(s))
        row = abs(y - y[i]) < .65 * h
        after = row & (x > x[i])
        before = row & (x < x[i])
        aligned = (abs(left - left[i]) < h) & ~row & (abs(y - y[i]) < 5*h)
        below = (y > y[i] + .65*h) & (y < y[i] + 2.8*h)
        result.append([
            (below & numeric).any(), (below & numeric).sum() / 4,
            (below & (abs(left - left[i]) < h)).any(),
            (left[i] - left.min()) / width, (y[i] - top.min()) / height,
            (right[i] - left[i]) / width, (bottom[i] - top[i]) / h,
            size / 20, sum(c.isalpha() for c in s) / size,
            sum(c.isdigit() for c in s) / size, sum(c.isupper() for c in s) / size,
            s.count(' ') / 3, ':' in s, s[:1].isalpha(), s[-1:].isdigit(),
            after.sum() / 4, before.sum() / 4, (after & numeric).sum() / 4,
            (before & numeric).sum() / 4, (after & numeric).any(),
            (before & numeric).any(), aligned.sum() / 4,
            (aligned & ~numeric).sum() / 4,
        ])
    return np.clip(result, 0, 2)


def initialize(n, rng):
    return [rng.normal(0, .3, (n, 32)), np.zeros(32),
            rng.normal(0, .2, 32), np.zeros(1)]


def forward(weights, x):
    w, b, v, c = weights
    hidden = np.tanh(x @ w + b)
    return hidden, 1 / (1 + np.exp(-np.clip(hidden @ v + c, -40, 40)))


def fit(weights, x, y, rng, epochs, rate):
    """Update all layers using Adam and class-weighted binary cross entropy."""
    m = [np.zeros_like(w) for w in weights]
    v = [np.zeros_like(w) for w in weights]
    step = 0
    pos_weight = np.sqrt((1 - y.mean()) / y.mean())
    for _ in range(epochs):
        order = rng.permutation(len(x))
        for start in range(0, len(x), 96):
            ids = order[start:start+96]
            batch, target = x[ids], y[ids]
            hidden, prob = forward(weights, batch)
            error = (prob - target) * np.where(target, pos_weight, 1.) / len(ids)
            dh = error[:, None] * weights[2] * (1 - hidden**2)
            grads = [batch.T @ dh, dh.sum(axis=0), hidden.T @ error, error.sum()]
            step += 1
            for j, grad in enumerate(grads):
                m[j] = .9*m[j] + .1*grad
                v[j] = .999*v[j] + .001*grad**2
                weights[j] -= rate * (m[j] / (1-.9**step)) / (np.sqrt(v[j] / (1-.999**step)) + 1e-8)


def names(weights, boxes):
    if not boxes:
        return []
    _, probabilities = forward(weights, features(boxes))
    return [box[4] for box, p in zip(boxes, probabilities) if p >= .5]
