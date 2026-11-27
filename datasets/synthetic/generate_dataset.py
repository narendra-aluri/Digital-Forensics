"""
Synthetic Dataset Generator for ForensicAI Artifact Classifier
Generates training and testing CSV datasets for the ML classifier.

Usage:
    python datasets/synthetic/generate_dataset.py

Output:
    datasets/training/artifacts_training.csv  (80%)
    datasets/testing/artifacts_testing.csv    (20%)
"""

import os
import csv
import random
import math
from pathlib import Path

# ─── Seed for reproducibility ───────────────────────────────────────────────
random.seed(42)

# ─── Category definitions ────────────────────────────────────────────────────
CATEGORIES = {
    "Communication Records": {
        "extensions": ["db", "sqlite", "sqlite3", "json", "xml", "csv", "msgstore", "crypt12", "crypt14"],
        "size_range": (10, 500),          # KB
        "entropy_range": (3.5, 7.2),
        "has_text": (0.75, 0.25),         # (prob_true, prob_false)
        "is_sqlite": 0.60,
        "is_json": 0.25,
        "has_media_sig": 0.05,
        "word_count_range": (100, 50000),
        "count": 80,
    },
    "Documents": {
        "extensions": ["pdf", "docx", "doc", "txt", "odt", "rtf", "pptx", "xlsx", "xls", "md"],
        "size_range": (5, 2000),
        "entropy_range": (3.0, 6.5),
        "has_text": (0.95, 0.05),
        "is_sqlite": 0.00,
        "is_json": 0.03,
        "has_media_sig": 0.08,
        "word_count_range": (50, 100000),
        "count": 85,
    },
    "Images": {
        "extensions": ["jpg", "jpeg", "png", "gif", "bmp", "webp", "heic", "tiff", "svg"],
        "size_range": (5, 8000),
        "entropy_range": (6.5, 8.0),
        "has_text": (0.10, 0.90),
        "is_sqlite": 0.00,
        "is_json": 0.00,
        "has_media_sig": 0.98,
        "word_count_range": (0, 50),
        "count": 80,
    },
    "Videos": {
        "extensions": ["mp4", "mkv", "avi", "mov", "flv", "wmv", "3gp", "webm"],
        "size_range": (500, 500000),
        "entropy_range": (7.0, 8.0),
        "has_text": (0.05, 0.95),
        "is_sqlite": 0.00,
        "is_json": 0.00,
        "has_media_sig": 0.97,
        "word_count_range": (0, 20),
        "count": 70,
    },
    "Audio": {
        "extensions": ["mp3", "wav", "aac", "ogg", "flac", "m4a", "opus", "wma"],
        "size_range": (100, 50000),
        "entropy_range": (6.0, 7.8),
        "has_text": (0.05, 0.95),
        "is_sqlite": 0.00,
        "is_json": 0.00,
        "has_media_sig": 0.95,
        "word_count_range": (0, 30),
        "count": 60,
    },
    "Application Databases": {
        "extensions": ["db", "sqlite", "sqlite3", "ldb", "mdb", "accdb", "frm", "ibd"],
        "size_range": (50, 100000),
        "entropy_range": (3.0, 6.5),
        "has_text": (0.40, 0.60),
        "is_sqlite": 0.80,
        "is_json": 0.05,
        "has_media_sig": 0.02,
        "word_count_range": (0, 5000),
        "count": 70,
    },
    "Cache Files": {
        "extensions": ["cache", "tmp", "log", "dat", "bin", "bak", "swp", "lock", "idx"],
        "size_range": (1, 10000),
        "entropy_range": (1.5, 7.5),
        "has_text": (0.30, 0.70),
        "is_sqlite": 0.08,
        "is_json": 0.08,
        "has_media_sig": 0.05,
        "word_count_range": (0, 500),
        "count": 60,
    },
    "Unknown": {
        "extensions": ["001", "002", "enc", "crypt", "part", "crdownload", "partial", "~"],
        "size_range": (1, 50000),
        "entropy_range": (1.0, 8.0),
        "has_text": (0.20, 0.80),
        "is_sqlite": 0.03,
        "is_json": 0.03,
        "has_media_sig": 0.05,
        "word_count_range": (0, 1000),
        "count": 45,
    },
}

COLUMNS = [
    "file_extension",
    "file_size_kb",
    "has_text_content",
    "byte_entropy",
    "is_sqlite",
    "is_json",
    "has_media_signature",
    "word_count",
    "label",
]


def _rand_bool(prob_true: float) -> int:
    """Return 1 with probability prob_true, else 0."""
    return 1 if random.random() < prob_true else 0


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def generate_row(label: str, cfg: dict) -> dict:
    ext = random.choice(cfg["extensions"])

    size_lo, size_hi = cfg["size_range"]
    # Log-uniform distribution for file sizes
    log_lo = math.log(max(size_lo, 1))
    log_hi = math.log(max(size_hi, 1))
    file_size_kb = round(math.exp(random.uniform(log_lo, log_hi)), 2)

    prob_text = cfg["has_text"][0]
    has_text = _rand_bool(prob_text)

    ent_lo, ent_hi = cfg["entropy_range"]
    entropy = round(random.uniform(ent_lo, ent_hi), 4)
    # Add slight noise
    entropy = round(_clamp(entropy + random.gauss(0, 0.1), 0.0, 8.0), 4)

    is_sqlite = _rand_bool(cfg["is_sqlite"])
    is_json = _rand_bool(cfg["is_json"])
    has_media_sig = _rand_bool(cfg["has_media_sig"])

    wc_lo, wc_hi = cfg["word_count_range"]
    if has_text:
        word_count = random.randint(wc_lo, max(wc_lo + 1, wc_hi))
    else:
        word_count = random.randint(0, min(50, wc_hi))

    return {
        "file_extension": ext,
        "file_size_kb": file_size_kb,
        "has_text_content": has_text,
        "byte_entropy": entropy,
        "is_sqlite": is_sqlite,
        "is_json": is_json,
        "has_media_signature": has_media_sig,
        "word_count": word_count,
        "label": label,
    }


def generate_dataset() -> list[dict]:
    rows: list[dict] = []
    for label, cfg in CATEGORIES.items():
        for _ in range(cfg["count"]):
            rows.append(generate_row(label, cfg))
    # Shuffle
    random.shuffle(rows)
    return rows


def save_csv(rows: list[dict], path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def print_statistics(rows: list[dict], split_name: str) -> None:
    from collections import Counter
    labels = [r["label"] for r in rows]
    counts = Counter(labels)
    total = len(rows)
    print(f"\n{'─'*50}")
    print(f"  {split_name}  ({total} rows)")
    print(f"{'─'*50}")
    for label in CATEGORIES:
        n = counts.get(label, 0)
        bar = "█" * int(n / total * 30)
        print(f"  {label:<30} {n:>4}  {bar}")
    print(f"{'─'*50}")
    print(f"  Total                          {total:>4}")


def main():
    base = Path(__file__).resolve().parent.parent  # datasets/
    train_path = str(base / "training" / "artifacts_training.csv")
    test_path  = str(base / "testing"  / "artifacts_testing.csv")

    all_rows = generate_dataset()
    total = len(all_rows)
    split = int(total * 0.8)
    train_rows = all_rows[:split]
    test_rows  = all_rows[split:]

    save_csv(train_rows, train_path)
    save_csv(test_rows,  test_path)

    print("\n✅  Dataset generation complete!")
    print(f"   Training CSV → {train_path}")
    print(f"   Testing  CSV → {test_path}")
    print_statistics(train_rows, "TRAINING SET")
    print_statistics(test_rows,  "TESTING SET")
    print(f"\n   Grand total rows : {total}")
    print(f"   Training rows    : {len(train_rows)}")
    print(f"   Testing  rows    : {len(test_rows)}")
    print()


if __name__ == "__main__":
    main()
