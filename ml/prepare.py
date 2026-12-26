"""Download and inspect receipt datasets separately from the local ledger."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
GST = "Divya52/indian-gst-invoices"
SOURCES = {
    "cord": ("naver-clova-ix/cord-v2", None, 1000),
    "synthetic": (GST, "synthetic", 2000),
    "regional": (GST, "regional", 40),
    "injection": (GST, "injection", 24),
}


def partition(name, splits):
    """Keep source rows separate and reject unexpected splits before training."""
    if name in ("injection", "regional"):
        return {f"evaluation_{key}": rows for key, rows in splits.items()}
    groups = {}
    for key, rows in splits.items():
        labels = rows["split"] if name == "synthetic" else [key] * len(rows)
        indices = {}
        for i, label in enumerate(labels):
            role = {"val": "validation", "dev": "validation"}.get(label, label)
            if role not in ("train", "validation", "test"):
                raise ValueError(f"Unexpected split in {name}: {label!r}")
            if key != "train" and role == "train":
                raise ValueError(f"Conflicting train label in {name}/{key}")
            indices.setdefault(role, []).append(i)
        for role, selected in indices.items():
            if role in groups:
                raise ValueError(f"Multiple source splits contain {name}/{role}")
            groups[role] = rows.select(selected)
    if set(groups) != {"train", "validation", "test"}:
        raise ValueError(f"Incomplete splits for {name}: {list(groups)}")
    return groups


def audit(collections):
    """Decode each row once and report coverage without exporting any receipt text."""
    seen = {}
    report = {"splits": {}, "duplicate_pairs": [], "invalid": []}
    for name, groups in collections.items():
        for role, rows in groups.items():
            key = f"{name}/{role}"
            print(f"Checking {key} ({len(rows)} images)", flush=True)
            fields = Counter()
            layouts = Counter()
            stats = {"rows": len(rows), "decoded": 0, "with_items": 0,
                     "with_total": 0, "with_word_boxes": 0,
                     "field_counts": fields, "layouts": layouts}
            report["splits"][key] = stats
            for index in range(len(rows)):
                ref = f"{key}/{index}"
                try:
                    row = rows[index]
                    with row["image"].convert("RGB") as image:
                        digest = hashlib.sha256(str(image.size).encode())
                        digest.update(image.tobytes())
                    first = seen.setdefault(digest.digest(), ref)
                    if first != ref:
                        report["duplicate_pairs"].append([first, ref])
                    label = row["ground_truth" if name == "cord" else "label"]
                    if isinstance(label, str):
                        label = json.loads(label)
                    if not isinstance(label, dict) or not label:
                        raise ValueError("Expected nonempty annotation")
                    if name == "cord":
                        parsed = label.get("gt_parse") or {}
                        items = parsed.get("menu")
                        total = (parsed.get("total") or {}).get("total_price")
                        boxes = any(word.get("quad") for line in label.get("valid_line", [])
                                    for word in line.get("words", []))
                    else:
                        parsed = label
                        items = parsed.get("line_items") or parsed.get("items")
                        total = (parsed.get("totals") or {}).get("grand_total")
                        boxes = False
                    fields.update(k for k, v in parsed.items() if v is not None)
                    if row.get("layout"):
                        layouts[str(row["layout"])] += 1
                    stats["with_items"] += int(bool(items))
                    stats["with_total"] += int(total is not None and total != "")
                    stats["with_word_boxes"] += int(boxes)
                    stats["decoded"] += 1
                except (ValueError, OSError, TypeError, KeyError, AttributeError, IndexError) as exc:
                    report["invalid"].append({"row": ref, "error": type(exc).__name__})
    report["train_overlap"] = [
        pair for pair in report["duplicate_pairs"]
        if ("/train/" in pair[0]) != ("/train/" in pair[1])
    ]
    return report


def load_receipts():
    DATA.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HUB_CACHE", str(DATA / "hub"))
    from datasets import load_dataset

    collections = {}
    for name, (repo, config, expected) in SOURCES.items():
        print(f"Loading {repo} ({config or 'default'})", flush=True)
        source = load_dataset(repo, name=config, cache_dir=str(DATA / "datasets"))
        groups = partition(name, source)
        count = sum(len(rows) for rows in groups.values())
        if count != expected:
            raise ValueError(f"{name} has {count} rows, expected {expected}. Check dataset revision.")
        collections[name] = groups
    return collections


if __name__ == "__main__":
    datasets_by_source = load_receipts()
    counts = {name: {role: len(rows) for role, rows in groups.items()}
              for name, groups in datasets_by_source.items()}
    (DATA / "counts.json").write_text(json.dumps(counts, indent=2), encoding="utf-8")
    report = audit(datasets_by_source)
    (DATA / "audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Invalid rows: {len(report['invalid'])}. Training overlaps: {len(report['train_overlap'])}.")
    if report["invalid"] or report["train_overlap"]:
        raise SystemExit("Inspect ml/data/audit.json before using these datasets.")
