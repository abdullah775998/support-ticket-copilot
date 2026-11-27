"""Index explicit policy sections and retrieve them with SQLite FTS5."""
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3
from threading import Lock


_WORD = re.compile(r"[^\W_]+")
_SECTION = re.compile(r"^## (.+)$", re.MULTILINE)
_STOP_WORDS = frozenset("""
a about after am an and are as at be been before but by can could did do does for
from had has have how i if in is it its just me my of on or our please s so t
than that the their them then there they this to up us was we were what when
where which who why will with would you your
""".split())


@dataclass(frozen=True)
class Passage:
    id: str
    title: str
    heading: str
    text: str


def load_passages(directory: Path) -> tuple[Passage, ...]:
    passages = []
    for path in sorted(directory.glob("*.md")):
        markdown = path.read_text(encoding="utf-8")
        passages.extend(parse_document(path.stem, markdown))
    if not passages:
        raise ValueError(f"No policy passages found in {directory}.")
    return tuple(passages)


def parse_document(document: str, markdown: str) -> tuple[Passage, ...]:
    passages = []
    title_line, _, _ = markdown.partition("\n")
    title = title_line.removeprefix("# ").strip()
    sections = list(_SECTION.finditer(markdown))
    if not title_line.startswith("# ") or not title or not sections:
        raise ValueError(f"Policy {document} needs a title and at least one section.")

    for index, section in enumerate(sections):
        heading = section[1].strip()
        end = sections[index + 1].start() if index + 1 < len(sections) else len(markdown)
        body = markdown[section.end():end].strip()
        slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")
        if not body or not slug:
            raise ValueError(f"Policy {document} has an empty section or heading.")
        passages.append(Passage(f"{document}#{slug}", title, heading, body))

    if len({p.id for p in passages}) != len(passages):
        raise ValueError("Use unique section headings.")
    return tuple(passages)


class PolicySearch:
    """An in-memory index that is built once and only read after construction."""

    def __init__(self, passages: Iterable[Passage]):
        passages = tuple(passages)
        if len({passage.id for passage in passages}) != len(passages):
            raise ValueError("Policy passage IDs must be unique.")

        # Streamlit sessions may share this resource across threads.
        self._lock = Lock()
        self._connection = sqlite3.connect(":memory:", check_same_thread=False)
        try:
            self._connection.execute("""
                CREATE VIRTUAL TABLE policies USING fts5(
                    passage_id UNINDEXED, title, heading, body,
                    tokenize='porter unicode61'
                )
            """)
            self._connection.executemany(
                "INSERT INTO policies VALUES (?, ?, ?, ?)",
                ((p.id, p.title, p.heading, p.text) for p in passages),
            )
            self._connection.commit()
        except Exception:
            self._connection.close()
            raise

    def search(self, ticket: str, *, limit: int = 3) -> tuple[Passage, ...]:
        if limit < 1:
            raise ValueError("Search limit must be positive.")
        words = _WORD.findall(ticket.lower())
        terms = dict.fromkeys(word for word in words if word not in _STOP_WORDS and len(word) > 1)
        if not terms:
            return ()

        # Extracted tokens cannot add FTS operators. Quote them for literal matching.
        query = " OR ".join(f'"{word}"' for word in list(terms)[:40])
        with self._lock:
            rows = self._connection.execute("""
                SELECT passage_id, title, heading, body
                FROM policies
                WHERE policies MATCH ?
                ORDER BY bm25(policies, 0, 0.5, 2, 1), passage_id
                LIMIT ?
            """, (query, limit)).fetchall()
        return tuple(Passage(*row) for row in rows)

    def close(self) -> None:
        with self._lock:
            self._connection.close()
