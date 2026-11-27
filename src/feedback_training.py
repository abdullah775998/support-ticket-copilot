"""Retrain an experimental classifier from the workspace's exported corrections."""
import argparse
import json
from pathlib import Path

from src.classifier import CATEGORIES, fit_classifier
from src.engine import DATA_DIR
from src.evaluate import read_cases


def experiment(records):
    training = read_cases(DATA_DIR / "training_tickets.csv")
    holdout = read_cases(DATA_DIR / "feedback_holdout.csv")
    normalize = lambda s: " ".join(s.casefold().split())
    excluded = {normalize(row["ticket"]) for row in holdout + read_cases(DATA_DIR / "evaluation_tickets.csv") + read_cases(DATA_DIR / "multi_issue_holdout.csv")}
    corrected = {}
    for record in sorted(records, key=lambda r: (r.get("created", ""), r.get("version", 0))):
        category = record.get("correct_category")
        if category in CATEGORIES and normalize(record["ticket"]) not in excluded:
            corrected[normalize(record["ticket"])] = {"ticket": record["ticket"], "category": category}
    candidate = {normalize(r["ticket"]): r for r in training}
    candidate.update(corrected)
    models = [fit_classifier(rows) for rows in [training, list(candidate.values())]]
    texts = [r["ticket"] for r in holdout]
    scores = [sum(int(a == r["category"]) for a, r in zip(model.predict(texts), holdout)) for model in models]
    return {"corrections": len(corrected), "baseline": scores[0], "candidate": scores[1], "total": len(holdout)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    args = parser.parse_args()
    print(json.dumps(experiment(json.loads(args.export.read_text(encoding="utf8"))), indent=2))
