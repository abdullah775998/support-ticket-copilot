"""Train a CPU-only ticket classifier from labeled examples."""
import csv
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


CATEGORIES = ("Damaged item", "Returns", "Shipping delay", "Billing error")


def train_classifier(path: Path, *, cohort: str | None = None) -> Pipeline:
    with path.open(encoding="utf-8", newline="") as source:
        rows = [row for row in csv.DictReader(source) if cohort is None or row.get("cohort") == cohort]

    return fit_classifier(rows)


def fit_classifier(rows: list[dict]) -> Pipeline:
    tickets = [row["ticket"].strip() for row in rows]
    labels = [row["category"] for row in rows]
    if not all(tickets) or set(labels) != set(CATEGORIES):
        raise ValueError("Training data must contain nonempty tickets for all four categories.")

    classifier = Pipeline([
        ("tfidf", TfidfVectorizer(stop_words="english", ngram_range=(1, 2))),
        ("classifier", LogisticRegression()),
    ])
    return classifier.fit(tickets, labels)
