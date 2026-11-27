import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import unittest

from src.classifier import CATEGORIES, train_classifier
from src.engine import DATA_DIR, TicketEngine
from src.policies import Passage, PolicySearch, load_passages


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = TicketEngine()
        cls.addClassCleanup(cls.engine.close)

    def test_headphone_ticket_returns_policy_with_stable_id_and_text(self):
        result = self.engine.analyze("  My headphones arrived broken. Can I get a replacement?  ")
        self.assertEqual(result.category, "Damaged item")
        self.assertEqual(result.ticket, "My headphones arrived broken. Can I get a replacement?")
        passage = result.passages[0]
        self.assertEqual(passage.id, "damaged-items#damage-on-arrival")
        self.assertEqual(passage.heading, "Damage on arrival")
        self.assertIn("14 calendar days", passage.text)

    def test_punctuation_and_fts_words_are_literal(self):
        result = self.engine.analyze('broken (headphones) "OR" replacement* -near')
        self.assertIn("damaged-items#damage-on-arrival", {p.id for p in result.passages})

    def test_empty_or_punctuation_only_input_is_rejected(self):
        for ticket in ("", "   ", "! ? #"):
            with self.subTest(ticket=ticket), self.assertRaises(ValueError):
                self.engine.analyze(ticket)

    def test_outside_policy_has_no_evidence(self):
        self.assertEqual(self.engine.analyze("Do you sponsor chess tournaments?").passages, ())

    def test_search_is_independent_of_classifier_label(self):
        result = self.engine.analyze("The return was late but the card was charged twice.")
        self.assertIn("billing-errors#duplicate-charges", {p.id for p in result.passages})

    def test_shared_index_can_be_read_from_multiple_threads(self):
        tickets = ["duplicate card charge", "change-of-mind returns", "tracking shows delivered"]
        with ThreadPoolExecutor(max_workers=3) as workers:
            results = list(workers.map(self.engine.analyze, tickets))
        self.assertEqual([a.passages[0].id for a in results], [
            "billing-errors#duplicate-charges",
            "returns#change-of-mind-returns",
            "shipping-delays#delivered-but-missing",
        ])

    def test_duplicate_passage_ids_are_rejected(self):
        passage = Passage("same", "Store policy", "Heading", "Policy text")
        with self.assertRaisesRegex(ValueError, "unique"):
            PolicySearch([passage, passage])

    def test_train_and_evaluation_fixtures_are_disjoint_and_have_valid_ids(self):
        def rows(path: Path):
            with path.open(encoding="utf-8", newline="") as source:
                return list(csv.DictReader(source))

        training = rows(DATA_DIR / "training_tickets.csv")
        evaluation = rows(DATA_DIR / "evaluation_tickets.csv")
        self.assertEqual(set(train_classifier(DATA_DIR / "training_tickets.csv").classes_), set(CATEGORIES))
        vocabulary = {case["ticket"].casefold() for case in training}
        ids = {passage.id for passage in load_passages(DATA_DIR / "policies")}
        for category in CATEGORIES:
            self.assertEqual(sum(case["category"] == category for case in training), 34)
            self.assertEqual(sum(case["category"] == category for case in evaluation), 10)
        for case in evaluation:
            with self.subTest(case=case["id"]):
                self.assertNotIn(case["ticket"].casefold(), vocabulary)
                self.assertTrue(set(case["acceptable_passage_ids"].split("|")) <= ids)
