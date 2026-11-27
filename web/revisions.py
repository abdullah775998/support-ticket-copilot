"""Workspace handbook snapshots, prior reviews, and reviewer annotations."""
from dataclasses import asdict
from difflib import SequenceMatcher
import re

from sqlalchemy import Column, Integer, JSON, String, Table, select
from src.policies import Passage


def tables(meta):
    revisions = Table("policy_revisions", meta,
        Column("owner", String(64), primary_key=True),
        Column("version", Integer, primary_key=True),
        Column("document", String(80), nullable=False),
        Column("passages", JSON, nullable=False))
    history = Table("review_history", meta,
        Column("owner", String(64), primary_key=True),
        Column("ticket_id", String(36), primary_key=True),
        Column("version", Integer, primary_key=True),
        Column("snapshot", JSON, nullable=False))
    feedback = Table("review_feedback", meta,
        Column("owner", String(64), primary_key=True),
        Column("ticket_id", String(36), primary_key=True),
        Column("version", Integer, primary_key=True),
        Column("data", JSON, nullable=False))
    return revisions, history, feedback


def handbook(conn, table, owner, base, version=None):
    stmt = select(table).where(table.c.owner == owner)
    if version is not None:
        stmt = stmt.where(table.c.version <= version)
    row = conn.execute(stmt.order_by(table.c.version.desc()).limit(1)).mappings().first()
    if not row:
        return 1, base
    return row["version"], tuple(Passage(**item) for item in row["passages"])


def markdown(passages):
    return "# " + passages[0].title + "\n\n" + "\n\n".join(
        f"## {p.heading}\n\n{p.text}" for p in passages)


def changes(previous, current):
    before = {p.id: p for p in previous}
    after = {p.id: p for p in current}
    result = []
    for key in sorted(before.keys() | after.keys()):
        old, new = before.get(key), after.get(key)
        if old == new:
            continue
        old_text = f"{old.title} / {old.heading}\n{old.text}" if old else ""
        new_text = f"{new.title} / {new.heading}\n{new.text}" if new else ""
        left, right = (re.findall(r"\s+|[^\s]+", text) for text in (old_text, new_text))
        chunks = []
        for op, a, b, c, d in SequenceMatcher(None, left, right, autojunk=False).get_opcodes():
            if op in ("replace", "delete"):
                chunks.append(("del", "".join(left[a:b])))
            if op in ("replace", "insert"):
                chunks.append(("ins", "".join(right[c:d])))
            if op == "equal":
                chunks.append(("same", "".join(left[a:b])))
        result.append({"id": key, "heading": (new or old).heading, "chunks": chunks})
    return result


def impacted(row, current):
    return [p["id"] for p in row["evidence"] if current.get(p["id"]) != p]


def current_map(passages):
    return {p.id: asdict(p) for p in passages}
