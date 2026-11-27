"""Measure classification and policy retrieval using the bundled evaluation data."""
import argparse
import csv
import json
from collections import Counter
from contextlib import closing
from pathlib import Path

from src.classifier import CATEGORIES, train_classifier
from src.checklist import RULES, in_reply, in_ticket
from src.comparison import CharacterSearch
from src.policies import load_passages
from src.engine import DATA_DIR, TicketEngine


def read_cases(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="Write the public evaluation snapshot as JSON.")
    args = parser.parse_args()
    examples = []
    training = read_cases(DATA_DIR / "training_tickets.csv")
    cases = read_cases(DATA_DIR / "evaluation_tickets.csv")
    edge_cases = read_cases(DATA_DIR / "edge_cases.csv")
    print(f"Training tickets: {len(training)}")
    print(f"Scored evaluation tickets: {len(cases)}")

    baseline = train_classifier(DATA_DIR / "training_tickets.csv", cohort="original")
    original_predictions = baseline.predict([case["ticket"] for case in cases])
    breakdown = {label: Counter() for label in CATEGORIES}
    alternate = CharacterSearch(load_passages(DATA_DIR / "policies"), training)
    category_hits = 0
    retrieval_hits = 0
    misses = []
    with closing(TicketEngine()) as engine:
        for case, previous in zip(cases, original_predictions):
            analysis = engine.analyze(case["ticket"])
            actual = [passage.id for passage in analysis.passages]
            expected = case["acceptable_passage_ids"].split("|")
            hit = bool(set(expected).intersection(actual))
            other = alternate.search(case["ticket"])
            examples.append({"ticket": case["ticket"], "category": case["category"], "baseline": str(previous),
                             "prediction": analysis.category, "sources": actual, "expected": expected,
                             "hit": hit, "alternate": other, "alternate_hit": bool(set(expected).intersection(other))})
            counts = breakdown[case["category"]]
            counts["cases"] += 1
            counts["baseline"] += int(previous == case["category"])
            counts["expanded"] += int(analysis.category == case["category"])
            counts["hit"] += int(hit)
            if analysis.category == case["category"]:
                category_hits += 1
            else:
                misses.append(f"{case['id']} category: expected {case['category']}, got {analysis.category}")
            if hit:
                retrieval_hits += 1
            else:
                misses.append(f"{case['id']} retrieval: expected {expected}, got {actual}")

        print(f"Classifier accuracy: {category_hits}/{len(cases)} ({category_hits / len(cases):.1%})")
        print(f"Retrieval hit@3: {retrieval_hits}/{len(cases)} ({retrieval_hits / len(cases):.1%})")
        print("Category | original classifier | expanded classifier | retrieval hits | cases")
        for category, counts in breakdown.items():
            print(category, counts["baseline"], counts["expanded"], counts["hit"], counts["cases"], sep=" | ")
        print("Scored misses:")
        for miss in misses or ["None"]:
            print(f"  {miss}")

        mixed = read_cases(DATA_DIR / "multi_issue_holdout.csv")
        for row in mixed:
            row["prediction"] = engine.analyze(row["ticket"]).category
        mixed_hits = sum(row["prediction"] == row["category"] for row in mixed)
        print("Multi-issue primary category:", mixed_hits, "/", len(mixed))
        probes = (DATA_DIR / "outside_policy.txt").read_text(encoding="utf8").splitlines()
        outside = [{"ticket": q, "sources": [p.id for p in engine.analyze(q).passages],
                    "alternate": alternate.search(q)} for q in probes if q.strip()]
        print("Character retrieval hits:", sum(c["alternate_hit"] for c in examples), "/", len(cases))
        print("Out-of-scope questions returning passages (BM25, character, total):",
              sum(bool(c["sources"]) for c in outside), sum(bool(c["alternate"]) for c in outside), len(outside))
        print("Additional retrieval checks:")
        for case in edge_cases:
            analysis = engine.analyze(case["ticket"])
            retrieved = ", ".join(passage.id for passage in analysis.passages)
            print(f"  {case['id']}: {retrieved or 'no passages'}")

        example = engine.analyze(cases[0]["ticket"])
        print(f"Example: {example.ticket}")
        print(f"  Category: {example.category}")
        for rank, passage in enumerate(example.passages, start=1):
            print(f"  {rank}. {passage.title} > {passage.heading} [{passage.id}]")
            if rank == 1:
                print(f"     {passage.text}")
    checklist_cases = read_cases(DATA_DIR / "checklist_cases.csv")
    missing = caught = complete = flagged = 0
    for case in checklist_cases:
        rules = RULES[case["passage_id"]]
        actual = {r.label for r in rules if not in_ticket(r, case["ticket"]) and not in_reply(r, case["reply"])}
        expected = set(filter(None, case["missing"].split("|")))
        missing += len(expected)
        caught += len(expected & actual)
        if not expected:
            complete += 1
            flagged += bool(actual)
        if actual != expected:
            print(f"Checklist mismatch {case['id']}: expected {sorted(expected)}, flagged {sorted(actual)}")
    print(f"Checklist: {caught}/{missing} labeled omissions flagged; {flagged}/{complete} complete replies flagged.")
    if args.report:
        report = {"training": len(training), "cases": examples, "total": len(cases),
                  "baseline_hits": sum(c["baseline"] for c in breakdown.values()),
                  "category_hits": category_hits, "retrieval_hits": retrieval_hits,
                  "mixed": mixed, "mixed_hits": mixed_hits,
                  "alternate_hits": sum(c["alternate_hit"] for c in examples), "outside": outside,
                  "categories": breakdown, "checklist_cases": len(checklist_cases),
                  "omissions": missing, "detected": caught, "complete": complete, "flagged": flagged}
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Generation is exercised by offline fixtures in the test suite.")


if __name__ == "__main__":
    main()
