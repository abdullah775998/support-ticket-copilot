# Support Ticket Copilot · Portfolio website

## Product and release

A visitor can open a public landing page, try a fictional customer ticket, inspect the exact policy evidence, draft or write a response, approve it, and return to the saved review. A technical reviewer can follow the retrieval decision through the API, evaluation data, source code and tests.

The portfolio entry point is `web.server:app`. The original Streamlit app at `app.py` remains a runnable prototype. The portfolio version uses its tested engine and adds durable storage, browser-scoped ownership, custom web pages, and an HTTP API. Local implementation is available. The local demo supports optional Groq drafting. Hosted deployment and PostgreSQL verification are release activities.

## Pages and acceptance criteria

| Route | Visitor's job | Acceptance |
| --- | --- | --- |
| / | Understand what the tool does and open it | Hero demonstrates one real policy rule. Primary action opens workspace. Secondary action opens the case study. Measured results identify the test size. |
| /workspace | Create a fictional ticket or resume a saved review | Five starter scenarios, editable text, empty inbox and populated inbox. Submitting twice with the same request ID creates one record. |
| /workspace/{id} | Decide what to say | Inspect ranked passages, compare the reply against a source-specific policy checklist, draft manually or with Groq, edit, save, approve, reopen by saving an edit, delete. A failed update leaves typed text available. |
| /policies | Read the source material | Eight sections grouped by four policy documents, with contents links and stable section anchors. |
| /policy-versions | Publish workspace handbook revisions | Edit or upload a Markdown document, preview the diff, inspect older revisions and open impacted reviews. |
| /workspace/{id}/feedback | Annotate a reviewed ticket | Record a corrected category, expected passage or missing detail against a saved revision. |
| /feedback | Inspect and export reviewer corrections | Download a workspace JSON export or compare a candidate classifier on the separate 16-ticket holdout. |
| /case-study | Assess the engineering | Explain data flow, measured results, the baseline comparison and retrieval misses, browser identity, and trade-offs. Link to API reference. |
| /evaluation | Compare both classifier training cohorts and inspect retrieval misses | Filter held-out tickets by category, compare predictions and open expected and retrieved passages. |
| /docs and /openapi.json | Inspect API operations | FastAPI publishes the actual request and response contracts. |

## Architecture

```mermaid
flowchart LR
  Visitor[Browser] -->|HTML and assets| Web[FastAPI and Jinja]
  Visitor -->|JSON writes and workspace cookie| API[Ticket API]
  Web --> APIData[Owner-scoped SQL reads]
  API --> Core[TicketEngine]
  Core --> Classifier[TF-IDF and logistic regression]
  Core --> Search[SQLite FTS5 and BM25]
  Policies[Versioned Markdown] --> Search
  API -->|Save ticket and evidence snapshot| DB[(SQLite locally or PostgreSQL online)]
  APIData --> DB
  API -->|Explicit generate request| Adapter[Groq adapter]
  Adapter -->|Ticket and up to 3 passages| Groq[GroqCloud Free]
  Groq --> Adapter
  Adapter -->|Validated reply and citation IDs| API
```

One Python web service renders pages and receives same-origin API writes. Server-rendered HTML makes the landing page and library readable before JavaScript loads. A small browser script drives form submissions, displays errors and prevents repeated clicks. Jinja escapes ticket and reply text. The classifier and search index load once per server process. Start with one worker to fit a free instance.

**Two different storage jobs.** SQLite FTS5 builds a disposable search index from checked-in policies. SQLAlchemy stores mutable reviews in a separate database. Local reviews use `.local/reviews.sqlite3`. Hosted reviews use a Neon PostgreSQL connection through `DATABASE_URL`. A Render deployment requires the database setting because its filesystem is ephemeral.

## Review data and lifecycle

| tickets column | Meaning |
| --- | --- |
| id / owner | UUID primary key and indexed SHA-256 digest of an opaque random browser token |
| ticket / category | Original fictional request and model prediction |
| evidence | JSON snapshot of up to three ranked passages with ID, title, heading and exact text |
| reply / citations / origin | Current reply, original generated citation IDs, and manual/generated/edited provenance |
| status / version / updated | Open, In review or Approved, integer for concurrency control, and UTC timestamp |

```mermaid
stateDiagram-v2
  [*] --> Open: Create and analyze
  Open --> In_review: Generate or save a reply
  Open --> Approved: Approve a written reply
  In_review --> Approved: Approve
  Approved --> In_review: Save an edit or regenerate
  In_review --> In_review: Save or regenerate
  Open --> [*]: Delete
  In_review --> [*]: Delete
  Approved --> [*]: Delete
```

The backend owns classification, source selection and approval status. Each read and mutation filters by browser owner. The HttpOnly cookie lasts 30 days and uses Secure on the hosted service. A different browser starts with its own inbox. Clearing or losing the cookie loses access. Records persist until deletion or operator cleanup. Only fictional data belongs in this public demo. It stores the current revision rather than a full audit history. It never emails customers or issues refunds.

## API contract

| Method and path | Input | Result |
| --- | --- | --- |
| POST /api/tickets | Client UUID and ticket, 1–4000 characters | Classify, retrieve and save. Repeating the same owner's UUID and text returns that ticket. |
| GET /api/tickets | Workspace cookie | Summaries for the owner's inbox, most recently updated first. |
| GET /api/tickets/{id} | Workspace cookie | Current ticket, evidence, reply and version. An inaccessible ID returns 404. |
| POST /api/tickets/{id}/draft | Current version | Bounded Groq request, validated citations, saved reply. Missing key or quota leaves the previous review intact. |
| PUT /api/tickets/{id}/reply | Current version, nonblank reply up to 8000 characters, approve flag | Save a revision or approve. A stale version returns 409. |
| POST /api/policies/preview or /publish | Current handbook version, document slug and Markdown | Preview changes or publish the workspace snapshot. |
| POST /api/tickets/{id}/refresh | Ticket and handbook versions | Archive previous review, replace the evidence, clear old citations and reopen for approval. |
| POST /api/tickets/{id}/feedback | Ticket version and correction fields | Save a reviewer annotation with the original prediction, reply and evidence. |
| GET /api/feedback/export | Workspace cookie | Export private annotations as JSON. |
| POST /api/feedback/experiment | Workspace cookie | Train an in-memory candidate and compare on the isolated feedback holdout. |
| DELETE /api/tickets/{id} | Current version | Remove the owned review after confirmation. |
| GET /api/health | None | Check that the service can reach the review database. |

Browser writes send JSON and the `X-Review-Request: 1` header. The service does not enable cross-origin browser writes. Treat model output and documents as data. Resolve citations against only the retrieved snapshot. Human review remains essential because matching a source ID does not verify every claim.

## Design specification

Landing motion uses native CSS perspective on the ticket and evidence sheets. On fine pointers the stack tilts up to six degrees and settles on pointer exit. The workflow and evaluation sections reveal once on scroll. The “How it works” link is a native section anchor. Touch, keyboard and reduced-motion visitors can use every link and read every passage without triggering a hover effect.

Use the previously selected free MotionSites DeepThink reference for its restrained dark frame and prominent input. The portfolio pairs a navy header and hero (#111B3B) with a lime primary action (#DBF579), blue policy cards, and light reading surfaces. Local Manrope sets the interface and Instrument Serif italic sets the hero emphasis and quoted tickets. Pointer movement changes the tilt and light on the landing preview. Native scrolling adds bounded depth. Shared navigation, buttons and form states carry through all five pages. The quoted rule does more work than a decorative hero image. UI UX Pro Max informs focus visibility, reduced motion, responsive reading order and usable form labels. Design System supplies shared colors, spacing and button states. Brand guidance keeps copy tied to what the app actually does.

| Screen | Desktop layout | Narrow layout |
| --- | --- | --- |
| Landing | Product navigation, split hero, ticket and evidence preview, three workflow steps, evaluation strip, source links | Wrapped navigation, headline and CTA first, preview second, vertically stacked steps and results |
| Workspace | Sample selector and composer beside the saved-review inbox | Full-width controls and stacked review summaries |
| Review | Ticket quote followed by evidence at left and reply controls at right | Evidence, editor, status and actions in reading order |
| Library / case study | Sticky contents beside grouped handbook passages / linked technical narrative with evaluation figures | Contents above text, comfortable measure, wrapped headings |

Use CSS variables in `web/static/site.css` for ink, surface, action, outline and focus. Body text starts at 16px. Use local font assets with the accompanying OFL licenses. Keep form labels visible. Support reduced motion, keyboard navigation and visible focus. Use text to identify approval and offline states. Screenshots belong in `docs/images/` and must show actual fictional data.

## Release gates

1. **Foundation.** All existing engine tests pass. Verify both database dialects, retry behavior, stale-write conflicts, isolated browsers, and retrieval snapshots. Use a disposable Postgres instance in CI.
2. **Experience.** Exercise the landing CTA, all five visitor routes, a supported and unsupported ticket, offline drafting, edit/approve/delete and narrow-screen forms. Failures should preserve the current review.
3. **Portfolio release.** Refresh screenshots and measured counts, verify clean Python 3.12 installs, and run the GitHub workflow. Deploy `app.py` to Streamlit Community Cloud for a session-based demo and verify a live draft and approval while signed out. For the full FastAPI website, use a Python or Docker host with PostgreSQL and prove a saved review survives a service restart. Record public URLs after testing them.

For launch commands, provider settings and cost controls see [README.md](README.md). For the implementation and release workflow use [PROMPT.md](PROMPT.md).
