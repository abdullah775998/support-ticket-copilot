"""Combine classification and policy retrieval for one ticket."""
from dataclasses import dataclass
from pathlib import Path

from src.classifier import train_classifier
from src.policies import Passage, PolicySearch, load_passages


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@dataclass(frozen=True)
class TicketAnalysis:
    ticket: str
    category: str
    passages: tuple[Passage, ...]


class TicketEngine:
    def __init__(self, data_dir: Path = DATA_DIR):
        self._classifier = train_classifier(data_dir / "training_tickets.csv")
        self._policies = PolicySearch(load_passages(data_dir / "policies"))

    def analyze(self, ticket: str, search: PolicySearch | None = None) -> TicketAnalysis:
        ticket = ticket.strip()
        if not any(character.isalnum() for character in ticket):
            raise ValueError("Enter a ticket with at least one letter or number.")

        return TicketAnalysis(
            ticket,
            str(self._classifier.predict([ticket])[0]),
            (search or self._policies).search(ticket),
        )

    def close(self) -> None:
        self._policies.close()
