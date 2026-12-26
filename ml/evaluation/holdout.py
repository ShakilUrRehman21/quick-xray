"""Score unseen, locally labelled uploads. Emit aggregate statistics only."""
import hashlib
import json
from pathlib import Path

from ml.evaluation.benchmark_platforms import Case, PLATFORMS, ROOT, benchmark_client, run
from ml.evaluation.score_platforms import aggregate

DATA = ROOT / "ml" / "data"
HOLDOUT = DATA / "holdout"
FORMATS = {".jpg", ".jpeg", ".webp", ".png", ".pdf"}


def validated_cases(directory, prior):
    """Reject known files and duplicate orders before any OCR runs."""
    directory = directory.resolve()
    rows = json.loads((directory / "labels.json").read_text(encoding="utf8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("Provide a nonempty list of labelled receipts")
    seen = set(prior)
    orders = set()
    cases = []
    for row in rows:
        path = (directory / row["file"]).resolve()
        if not path.is_relative_to(directory) or path.suffix.lower() not in FORMATS:
            raise ValueError("Expected a PDF or image inside the holdout directory")
        digest = hashlib.sha256(path.read_bytes()).digest()
        case = Case(**{k: v for k, v in row.items() if k != "file"})
        key = (PLATFORMS[case.service], case.receipt.casefold())
        if digest in seen or key in orders:
            raise ValueError("Repeated receipt or previously used file in holdout")
        if not case.items or len(case.fees) != 5 or "review" not in row:
            raise ValueError("Label items, five charges, and the expected review state")
        if not case.date and not case.review:
            raise ValueError("Incomplete dates require review")
        seen.add(digest)
        orders.add(key)
        cases.append((case, path, digest))
    return cases


def evaluate():
    prior = {hashlib.sha256(path.read_bytes()).digest()
             for folder in (DATA / "swiggy-private", DATA / "development", ROOT / "fixtures")
             for path in folder.rglob("*") if path.is_file() and path.suffix.lower() in FORMATS}
    cases = validated_cases(HOLDOUT, prior)
    results = []
    with benchmark_client() as client:
        for case, path, digest in cases:
            content = path.read_bytes()
            if hashlib.sha256(content).digest() != digest:
                raise ValueError("Input changed during evaluation")
            results.append(run(client, case, content))
    print(json.dumps(aggregate(results), indent=2))


if __name__ == "__main__":
    evaluate()
