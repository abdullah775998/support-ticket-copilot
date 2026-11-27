"""Same-origin portfolio pages and owner-scoped ticket API."""

import json
import os
import secrets
from contextlib import asynccontextmanager, closing
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy import (
    JSON,
    Column,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    delete,
    insert,
    select,
    update,
)
from sqlalchemy.exc import IntegrityError

from src.checklist import review_checks
from src.drafting import DraftStatus, GroqDraftGenerator, draft_reply
from src.classifier import CATEGORIES
from src.comparison import CharacterSearch
from src.evaluate import read_cases
from src.engine import DATA_DIR, TicketAnalysis, TicketEngine
from src.policies import Passage, PolicySearch, load_passages, parse_document
from src.feedback_training import experiment
from web.revisions import changes, current_map, handbook, impacted, markdown, tables

ROOT = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=ROOT / "templates")
meta = MetaData()
tickets = Table(
    "tickets",
    meta,
    Column("id", String(36), primary_key=True),
    Column("owner", String(64), nullable=False, index=True),
    Column("ticket", Text, nullable=False),
    Column("category", String(32), nullable=False),
    Column("evidence", JSON, nullable=False),
    Column("citations", JSON, nullable=False),
    Column("reply", Text, nullable=False),
    Column("status", String(20), nullable=False),
    Column("origin", String(20), nullable=False),
    Column("version", Integer, nullable=False),
    Column("updated", String(40), nullable=False),
)
revisions, history, corrections = tables(meta)

SAMPLES = [
    ("Broken headphones", "My headphones arrived broken. Can I get a replacement?"),
    (
        "Projector return",
        "Can I still return an unused projector I received twenty days ago?",
    ),
    ("Missing shipment", "My parcel was marked delivered but I never received it."),
    ("Duplicate charge", "My card was charged twice for one order."),
    ("Outside policy", "Do you sponsor chess tournaments?"),
]


def now():
    return datetime.now(UTC).isoformat()


@asynccontextmanager
async def lifespan(app):
    url = os.getenv("DATABASE_URL")
    if not url:
        if os.getenv("RENDER") or os.getenv("VERCEL"):
            raise RuntimeError(
                "Configure a persistent PostgreSQL DATABASE_URL before deploying."
            )
        folder = ROOT.parent / ".local"
        folder.mkdir(exist_ok=True)
        url = "sqlite:///" + (folder / "reviews.sqlite3").as_posix()
    url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    db = create_engine(url, pool_pre_ping=True)
    meta.create_all(db)
    app.state.db = db
    app.state.engine = TicketEngine()
    app.state.report = json.loads((DATA_DIR / "evaluation_report.json").read_text(encoding="utf-8"))
    app.state.policies = load_passages(DATA_DIR / "policies")
    app.state.alternate = CharacterSearch(app.state.policies, read_cases(DATA_DIR / "training_tickets.csv"))
    try:
        yield
    finally:
        app.state.engine.close()
        db.dispose()


app = FastAPI(title="Support Ticket Copilot", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=ROOT / "static"), name="assets")


@app.middleware("http")
async def browser_session(req: Request, call_next):
    mutates = req.method not in ("GET", "HEAD", "OPTIONS")
    if mutates and req.headers.get("X-Review-Request") != "1":
        return JSONResponse(
            {"detail": "Use the review workspace to submit changes."}, status_code=403
        )
    token = req.cookies.get("review_session")
    fresh = not token or len(token) != 43
    if fresh:
        token = secrets.token_urlsafe(32)
    req.state.owner = sha256(token.encode()).hexdigest()
    response = await call_next(req)
    if fresh:
        response.set_cookie(
            "review_session",
            token,
            httponly=True,
            samesite="lax",
            secure=bool(os.getenv("RENDER") or os.getenv("VERCEL")) or req.url.scheme == "https",
            max_age=30 * 86400,
        )
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def page(req, name, **context):
    return templates.TemplateResponse(
        request=req,
        name=name + ".html",
        context={"page": name, "repo_url": os.getenv("PUBLIC_REPO_URL", ""), **context},
    )


def owned(req, ticket_id):
    return (tickets.c.id == str(ticket_id)) & (tickets.c.owner == req.state.owner)


def record(req, ticket_id):
    with req.app.state.db.connect() as conn:
        row = (
            conn.execute(select(tickets).where(owned(req, ticket_id)))
            .mappings()
            .first()
        )
    if row is None:
        raise HTTPException(404, "Ticket unavailable in this workspace.")
    return {k: v for k, v in row.items() if k != "owner"}


def inbox(req):
    fields = (
        tickets.c.id,
        tickets.c.ticket,
        tickets.c.category,
        tickets.c.status,
        tickets.c.updated,
    )
    with req.app.state.db.connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                select(*fields)
                .where(tickets.c.owner == req.state.owner)
                .order_by(tickets.c.updated.desc())
            ).mappings()
        ]


def active_handbook(request, version=None):
    with request.app.state.db.connect() as conn:
        return handbook(conn, revisions, request.state.owner, request.app.state.policies, version)


def analyze(request, ticket, version, passages):
    if version == 1:
        return request.app.state.engine.analyze(ticket)
    with closing(PolicySearch(passages)) as index:
        return request.app.state.engine.analyze(ticket, index)


@app.get("/")
def home(request: Request):
    return page(request, "home", report=request.app.state.report)


@app.get("/workspace")
def workspace(request: Request):
    return page(
        request, "workspace", rows=inbox(request), samples=SAMPLES, nonce=str(uuid4())
    )


@app.get("/workspace/{ticket_id}")
def review(request: Request, ticket_id: UUID):
    item = record(request, ticket_id)
    current_version, passages = active_handbook(request)
    base = current_map(request.app.state.policies)
    with request.app.state.db.connect() as conn:
        archived = conn.scalars(select(history.c.snapshot).where(
            history.c.owner == request.state.owner, history.c.ticket_id == str(ticket_id)
        ).order_by(history.c.version.desc())).all()
    return page(
        request,
        "review",
        item=item,
        checks=review_checks(item["ticket"], [p for p in item["evidence"] if base.get(p["id"]) == p]),
        changed=impacted(item, current_map(passages)), handbook_version=current_version,
        archived=archived, active_ids={p.id for p in passages},
        online=bool(os.getenv("GROQ_API_KEY") and os.getenv("GROQ_MODEL")),
    )


@app.get("/policies")
def policies(request: Request, bundled: bool = False):
    version, passages = (1, request.app.state.policies) if bundled else active_handbook(request)
    return page(request, "policies", passages=passages, version=version)


@app.get("/case-study")
def case_study(request: Request):
    return page(request, "case", report=request.app.state.report)


@app.get("/evaluation")
def evaluation(request: Request, category: str = "", misses: bool = False, query: str = ""):
    report = request.app.state.report
    cases = [case for case in report["cases"]
             if (not category or case["category"] == category)
             and (not misses or not case["hit"] or case["prediction"] != case["category"])]
    rankings = None
    query = query.strip()
    if len(query) > 4000:
        raise HTTPException(422, "Enter a question under 4,001 characters.")
    if any(c.isalnum() for c in query):
        rankings = {"BM25": [p.id for p in request.app.state.engine.analyze(query).passages],
                    "Character + terminology": request.app.state.alternate.search(query)}
    return page(request, "evaluation", query=query, rankings=rankings, report=report, cases=cases, categories=CATEGORIES,
                category=category, misses=misses)


@app.get("/api/health")
def health(request: Request):
    with request.app.state.db.connect() as conn:
        conn.execute(select(1))
    return {"status": "ok"}


@app.get("/api/tickets")
def list_tickets(request: Request):
    return inbox(request)


@app.get("/api/tickets/{ticket_id}")
def read_ticket(request: Request, ticket_id: UUID):
    return record(request, ticket_id)


class NewTicket(BaseModel):
    ticket: str = Field(min_length=1, max_length=4000)
    id: UUID


class Version(BaseModel):
    version: int = Field(ge=1)


class Edit(Version):
    reply: str = Field(min_length=1, max_length=8000)
    approve: bool = False


@app.post("/api/tickets", status_code=201)
def create(request: Request, data: NewTicket):
    try:
        version, passages = active_handbook(request)
        analysis = analyze(request, data.ticket, version, passages)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        with request.app.state.db.begin() as conn:
            conn.execute(
                insert(tickets).values(
                    id=str(data.id),
                    owner=request.state.owner,
                    ticket=analysis.ticket,
                    category=analysis.category,
                    evidence=[asdict(p) for p in analysis.passages],
                    citations=[],
                    status="Open",
                    origin="manual",
                    reply="",
                    updated=now(),
                    version=1,
                )
            )
    except IntegrityError:
        previous = record(request, data.id)
        if previous["ticket"] != analysis.ticket:
            raise HTTPException(409, "This ticket identifier is already in use.")
    return {"id": str(data.id)}


def save(req, ticket_id, version, **values):
    with req.app.state.db.begin() as conn:
        changed = conn.execute(
            update(tickets)
            .where(owned(req, ticket_id), tickets.c.version == version)
            .values(version=version + 1, updated=now(), **values)
        ).rowcount
    if not changed:
        raise HTTPException(
            409, "This review changed. Reload the saved version before retrying."
        )
    return {"id": str(ticket_id), "version": version + 1}


@app.put("/api/tickets/{ticket_id}/reply")
def edit_reply(request: Request, ticket_id: UUID, data: Edit):
    old = record(request, ticket_id)
    reply = data.reply.strip()
    if not reply:
        raise HTTPException(422, "Enter a reply first.")
    origin = old["origin"]
    if old["reply"] != reply and origin == "retained":
        origin = "manual"
    if old["reply"] != reply and origin == "generated":
        origin = "edited"
    return save(
        request,
        ticket_id,
        data.version,
        reply=reply,
        origin=origin,
        status="Approved" if data.approve else "In review",
    )


@app.post("/api/tickets/{ticket_id}/draft")
def generate(request: Request, ticket_id: UUID, data: Version):
    old = record(request, ticket_id)
    if old["version"] != data.version:
        raise HTTPException(409, "Reload this review before generating again.")
    evidence = tuple(Passage(**p) for p in old["evidence"])
    result = draft_reply(
        TicketAnalysis(old["ticket"], old["category"], evidence),
        GroqDraftGenerator.from_environment(),
    )
    if not result.reply:
        raise HTTPException(
            503 if result.status == DraftStatus.UNAVAILABLE else 422, result.message
        )
    return save(
        request,
        ticket_id,
        data.version,
        reply=result.reply,
        origin="generated",
        citations=[p.id for p in result.citations],
        status="In review",
    )


@app.delete("/api/tickets/{ticket_id}", status_code=204)
def remove(request: Request, ticket_id: UUID, data: Version):
    record(request, ticket_id)
    with request.app.state.db.begin() as conn:
        changed = conn.execute(
            delete(tickets).where(
                owned(request, ticket_id), tickets.c.version == data.version
            )
        ).rowcount
        if changed:
            for table in (history, corrections):
                conn.execute(delete(table).where(table.c.owner == request.state.owner, table.c.ticket_id == str(ticket_id)))
    if not changed:
        raise HTTPException(409, "This review changed. Reload it first.")
    return Response(status_code=204)


class RevisionInput(Version):
    document: str = Field(max_length=80)
    markdown: str = Field(min_length=1, max_length=40000)


class RefreshInput(Version):
    handbook_version: int


class FeedbackInput(Version):
    correct_category: str = Field(default="", max_length=32)
    correct_source: str = Field(default="", max_length=240)
    missing_detail: str = Field(default="", max_length=2000)


@app.get("/policy-versions")
def policy_versions(request: Request, document: str = "damaged-items", revision: int | None = None):
    latest, active = active_handbook(request)
    selected = latest if revision is None else revision
    if not 1 <= selected <= latest:
        raise HTTPException(404, "Unknown handbook version.")
    _, selected_passages = active_handbook(request, selected)
    _, previous = active_handbook(request, max(1, selected - 1))
    documents = {p.id.split("#")[0]: p.title for p in active}
    if document not in documents:
        raise HTTPException(404, "Unknown policy document.")
    active_by_id = current_map(active)
    with request.app.state.db.connect() as conn:
        saved = conn.execute(select(tickets.c.id, tickets.c.ticket, tickets.c.citations,
            tickets.c.evidence, tickets.c.status).where(tickets.c.owner == request.state.owner)).mappings()
        affected = []
        for row in saved:
            changed = impacted(row, active_by_id)
            if changed:
                reason = "Cited passage changed" if set(changed).intersection(row["citations"]) else "Retrieved evidence changed"
                affected.append({"id": row["id"], "ticket": row["ticket"], "reason": reason})
    return page(request, "versions", latest=latest, selected=selected, documents=documents,
                document=document, source=markdown([p for p in active if p.id.startswith(document + "#")]),
                diff=changes(previous, selected_passages), affected=affected)


def proposed_revision(request, data):
    version, active = active_handbook(request)
    if data.version != version:
        raise HTTPException(409, "The handbook changed. Reload before publishing.")
    if not any(p.id.startswith(data.document + "#") for p in active):
        raise HTTPException(422, "Choose an existing policy document.")
    try:
        revised = parse_document(data.document, data.markdown.strip().replace("\r\n", "\n"))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    after = tuple(p for p in active if not p.id.startswith(data.document + "#")) + revised
    diff = changes(active, after)
    if not diff:
        raise HTTPException(422, "The document matches the active policy.")
    return after, diff


@app.post("/api/policies/preview")
def preview_revision(request: Request, data: RevisionInput):
    _, diff = proposed_revision(request, data)
    return {"changes": diff}


@app.post("/api/policies/publish")
def publish_revision(request: Request, data: RevisionInput):
    passages, _ = proposed_revision(request, data)
    try:
        with request.app.state.db.begin() as conn:
            conn.execute(insert(revisions).values(owner=request.state.owner, version=data.version+1,
                         document=data.document, passages=[asdict(p) for p in passages]))
    except IntegrityError as exc:
        raise HTTPException(409, "Another revision was published. Reload before retrying.") from exc
    return {"version": data.version + 1}


@app.post("/api/tickets/{ticket_id}/refresh")
def refresh_evidence(request: Request, ticket_id: UUID, data: RefreshInput):
    old = record(request, ticket_id)
    version, passages = active_handbook(request)
    if version != data.handbook_version or data.version != old["version"]:
        raise HTTPException(409, "Reload the current review and handbook before refreshing.")
    if not impacted(old, current_map(passages)):
        raise HTTPException(422, "Saved evidence already matches the handbook.")
    analysis = analyze(request, old["ticket"], version, passages)
    with request.app.state.db.begin() as conn:
        changed = conn.execute(update(tickets).where(owned(request, ticket_id), tickets.c.version==data.version)
            .values(version=data.version+1, updated=now(), evidence=[asdict(p) for p in analysis.passages],
                    status="In review", citations=[], origin="retained" if old["reply"] else "manual")).rowcount
        if not changed:
            raise HTTPException(409, "Reload the latest saved review.")
        conn.execute(insert(history).values(owner=request.state.owner, ticket_id=str(ticket_id),
                     version=data.version, snapshot=old))
    return {"version": data.version + 1}


def feedback_rows(request):
    with request.app.state.db.connect() as conn:
        rows = conn.scalars(select(corrections.c.data).where(corrections.c.owner == request.state.owner)
                            .order_by(corrections.c.ticket_id, corrections.c.version)).all()
    return sorted(rows, key=lambda row: row["created"])


@app.get("/workspace/{ticket_id}/feedback")
def annotate(request: Request, ticket_id: UUID):
    item = record(request, ticket_id)
    _, passages = active_handbook(request)
    return page(request, "annotate", item=item, categories=CATEGORIES, passages=passages)


@app.post("/api/tickets/{ticket_id}/feedback")
def add_feedback(request: Request, ticket_id: UUID, data: FeedbackInput):
    item = record(request, ticket_id)
    _, passages = active_handbook(request)
    if data.correct_category and (data.correct_category not in CATEGORIES or data.correct_category == item["category"]):
        raise HTTPException(422, "Choose a different category for this correction.")
    if data.correct_source and data.correct_source != "outside-policy" and data.correct_source not in {p.id for p in passages}:
        raise HTTPException(422, "Choose a section from the active handbook.")
    if not (data.correct_category or data.correct_source or data.missing_detail.strip()):
        raise HTTPException(422, "Enter at least one correction.")
    entry = {"ticket_id": str(ticket_id), "ticket": item["ticket"], "prediction": item["category"],
             "retrieved": item["evidence"], "reply": item["reply"], "citations": item["citations"],
             "correct_category": data.correct_category, "correct_source": data.correct_source,
             "missing_detail": data.missing_detail.strip(), "version": data.version, "created": now()}
    with request.app.state.db.begin() as conn:
        changed = conn.execute(update(tickets).where(owned(request,ticket_id), tickets.c.version == data.version)
                               .values(version=data.version+1, updated=now())).rowcount
        if not changed:
            raise HTTPException(409, "This ticket changed. Reload to annotate its latest revision.")
        conn.execute(insert(corrections).values(owner=request.state.owner, ticket_id=str(ticket_id),
                     version=data.version, data=entry))
    return {"version": data.version+1}


@app.get("/feedback")
def feedback_page(request: Request):
    return page(request, "feedback", entries=feedback_rows(request))


@app.get("/api/feedback/export")
def export_feedback(request: Request):
    return JSONResponse(feedback_rows(request), headers={"Content-Disposition": 'attachment; filename="corrections.json"'})


@app.post("/api/feedback/experiment")
def compare_feedback(request: Request):
    return experiment(feedback_rows(request))
