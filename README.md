# Support Ticket Copilot

A full-stack portfolio project for reviewing fictional customer support tickets. Open a ticket, read ranked store policies, write or generate a cited reply, and save the human review decision. The case study explains the architecture and the retrieval misses.

![Landing page showing a damaged-headphones ticket and the corresponding policy](docs/images/landing.png)

The homepage opens with a silent WebGL jet flyby on each load or reload, followed by a paper plane above the sample ticket and policy evidence. Select **Skip intro** or press Escape to jump to the hero. Reduced-motion settings show the static illustration, and the hero works if WebGL is unavailable. **Read the full policy** opens the exact handbook passage.

## Choose a demo

| Entry point | What visitors can try |
| --- | --- |
| [Full FastAPI website](https://support-ticket-copilot.vercel.app/) | Animated landing page, saved reviews, policy revisions and impact, reviewer feedback, and the evaluation explorer. |
| [Streamlit demo](https://abdullah775998-support-ticket-copilot.streamlit.app/) | Load a sample, classify it, read policy evidence, generate a cited draft with Groq, edit it and approve it for the current session. |

## Try it locally

From the repository root in PowerShell, using Python 3.12:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r web-requirements.txt
.\.venv\Scripts\python.exe -m uvicorn web.server:app --host 127.0.0.1 --port 8000
```

If the existing environment was created with uv, use `uv pip install --python .venv/Scripts/python.exe -r web-requirements.txt` to install dependencies. Open [the local website](http://127.0.0.1:8000/). Choose **Open workspace**, select **Broken headphones**, and click **Analyze and save ticket**. Check the 14-day reporting window, write a follow-up asking for the delivery date, and click **Approve reply**. Refresh to verify persistence. The default database is in the ignored `.local/` folder. All these steps run without Ollama, a GPU, or a paid API.

![Ticket detail with retrieved passages and an approved AI-assisted reply](docs/images/review.png)

## Try a policy change from start to finish

1. Save and approve a **Broken headphones** ticket in the workspace. Open **Policy versions**, select the damaged-items document, and change the reporting window from 14 to 7 days. You can edit the text or upload a Markdown replacement for that document.
2. Preview the section diff, publish the revision, then open the affected ticket from the impact report. The report distinguishes a changed citation from a changed passage that was only retrieved.
3. Refresh the evidence, check the retained reply against the new wording, edit and approve it again. The previous review and its evidence are available in the ticket history. Each browser workspace has its own handbook.
4. Open the ticket's correction form to record a category, a better policy source, or a missing detail. The **Reviewer feedback** page exports those records as JSON and runs a temporary classifier comparison on 16 separate labeled tickets. Only category corrections train that candidate. To reproduce a comparison locally, save the export as `.local/corrections.json` and run `python -m src.feedback_training .local/corrections.json` in the project environment.

## Enable AI drafting locally on Windows

Create a key in the [GroqCloud API Keys dashboard](https://console.groq.com/keys) under a Free organization. From the project root, use PowerShell 7 to open the key prompt.

```powershell
pwsh -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\start-local.ps1 -ConfigureGroq
```

Paste the key into the masked prompt. The launcher encrypts it for your Windows account and saves it under `.local/`. Stop any existing local server before starting the launcher:

```powershell
pwsh -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\start-local.ps1
```

In the workspace, analyze **Broken headphones** and click **Generate draft**. The launcher defaults to `openai/gpt-oss-20b`, which supports JSON Object Mode and is listed under Groq's free limits. Set `GROQ_MODEL` in your shell to select a different supported model. [Groq model card](https://console.groq.com/docs/model/openai/gpt-oss-20b) · [Groq free limits](https://console.groq.com/docs/rate-limits)

## What is implemented

| Layer | Responsibilities |
| --- | --- |
| Frontend | Server-rendered Jinja pages, responsive CSS and browser form handlers. Landing, saved reviews, review editor, policy library and engineering case study. |
| Backend | FastAPI ticket operations, owner-scoped reads, revision checks, citation validation and health endpoint. See the [local API reference](http://127.0.0.1:8000/docs). |
| AI and retrieval | CPU-only TF-IDF classifier, SQLite FTS5/BM25 over bundled Markdown, optional server-side Groq drafting. |
| Data service | SQLAlchemy transactions. SQLite locally, PostgreSQL with a hosted connection string. A revision stores the current reply and evidence snapshot. |
| Portfolio package | Real screenshots, technical case study, architecture and lifecycle diagrams, three substantial Codex prompts, GitHub Actions and a free Render blueprint. |

The 30-day anonymous cookie grants access to reviews in the same browser. Use fictional tickets only. Clearing cookies loses access to stored records. Delete individual reviews from the review screen. The app saves decisions for demonstration; it does not send messages. AI-written replies require manual checking even when the citation IDs resolve.

## Reproduce the measurements

```powershell
uv pip install --python .venv/Scripts/python.exe -r requirements.txt -r web-requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m src.evaluate
```

The expanded classifier scored **40/40** on held-out fictional tickets after training on **136** examples (34 per category). Training on the original 32 scored **37/40** on the same test set. SQLite retrieval found the expected source in the top three for **37/40**. All three retrieval misses involved damaged items. The alternative character n-gram retriever found the expected passage in 38/40. On 12 questions outside the handbook, BM25 returned evidence for 5 and the alternative for 4. The expanded classifier selected the labeled primary category for 7/8 separate multi-issue tickets. All sets are fictional. The workspace uses BM25, and the evaluation explorer lets you inspect both rankings.

The **Policy checklist** reads the selected evidence section and checks draft wording as you type. It offers reviewer-editable suggestions. For a generated reply citing damage on arrival, a missing delivery-date question triggers a policy-based follow-up when the ticket has no recognized arrival date. The checklist covers eight sections across four policy documents. On 20 labeled drafts it detected 12/12 labeled omissions and flagged 2/10 complete paraphrased replies. Reviewers retain control of approval.

Open [the local evaluation explorer](http://127.0.0.1:8000/evaluation) to compare predictions and inspect ranked evidence, including misses. Regenerate its checked-in snapshot after changing the corpus or rules with `python -m src.evaluate --report data/evaluation_report.json`.

The offline suite covers the original engine and Streamlit prototype plus the portfolio pages, API, ownership, saved approvals, concurrent edits and cited drafting with fixtures. Local release checks used SQLite and Chrome. The ticket workflow was exercised at 1440px and 390px, with additional layout checks at 320px, 768px and laptop widths. A live Groq completion also saved a draft with a valid policy citation in the local review editor. GitHub Actions passed against disposable PostgreSQL. In the public Vercel app, a signed-out visitor generated a Groq draft citing Damage on arrival, edited and approved it, and reopened the saved review. A separate browser session received a 404 for that review. The public Streamlit demo also passed a live cited draft and approval check.

To reproduce the browser check for draft replacement, run the following from the repository root with Chrome installed. It starts a temporary instance, uses a disposable SQLite database and simulates a quota error in the browser. The check exercises cancellation, retained editor text, saving, approval, reload and deletion.

```powershell
uv pip install --link-mode copy --python .venv/Scripts/python.exe playwright
.\.venv\Scripts\python.exe scripts/check_review_ui.py
.\.venv\Scripts\python.exe scripts/check_policy_workflow.py
```

## Repository guide

- [PROJECT.md](PROJECT.md) contains the route map, architecture diagram, database fields, review lifecycle, API contract and responsive layout specification.
- [AGENTS.md](AGENTS.md) describes project conventions and how MotionSites, UI UX Pro Max, Design System, Brand and Graphify fit the work.
- [PROMPT.md](PROMPT.md) includes three end-to-end prompts covering foundation, experience and public release.
- `web/` serves the portfolio. `src/` contains the shared ticket engine. `data/` holds fictional policies and datasets. `tests/` covers both interfaces and the engine.
- [render.yaml](render.yaml) and [.github/workflows/checks.yml](.github/workflows/checks.yml) describe the hosting and CI configuration. The earlier prototype can be run separately with `python -m streamlit run app.py` and uses session-only storage.

## Deploy the Streamlit demo

[Open the public Streamlit demo](https://abdullah775998-support-ticket-copilot.streamlit.app/).

1. Push the project to the intended GitHub repository. Confirm that `.local/`, `.env` and `.streamlit/secrets.toml` are absent from the published tree.
2. Open [Streamlit Community Cloud](https://share.streamlit.io/) and choose **Create app**. Choose the GitHub repository, its release branch, and `app.py` as the main file path. In **Advanced settings**, select **Python 3.12**. The service installs the pinned packages in root-level `requirements.txt`. [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
3. In **Advanced settings → Secrets**, add `GROQ_MODEL = "openai/gpt-oss-20b"` and `GROQ_API_KEY` using a key from a GroqCloud Free organization. For an existing app, use **App settings → Secrets**. Enter the key directly in that dashboard. [.streamlit/secrets.example.toml](.streamlit/secrets.example.toml) · [Streamlit secrets guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
4. Open the resulting public URL in a signed-out browser. Use **Broken headphones**, click **Generate draft**, check that the draft cites **Damage on arrival**, then edit and approve the reply. The approval lasts for that Streamlit session.

For the same startup locally, install `requirements.txt` in Python 3.12 and run:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.headless true
```

## Deploy the full website

### Vercel Hobby with Neon Free

Import this repository into a personal Vercel Hobby project for the fictional, non-commercial demo. The included Python configuration selects `web.server:app`, installs the pinned web dependencies, and keeps `app.py` available on Streamlit Community Cloud. [Vercel FastAPI guide](https://vercel.com/docs/frameworks/backend/fastapi) · [Hobby plan](https://vercel.com/docs/plans/hobby)

In the Vercel project settings, set `DATABASE_URL` to the private pooled PostgreSQL connection string from your Neon Free project. Set `GROQ_API_KEY` and `GROQ_MODEL` as server-side environment variables for live drafting. Deploy, open `/api/health`, and save and reopen an approved review from a second deployment of the same application in the same browser. Use the included Vercel address and stay within each service's free limits.

### Render blueprint

The architecture targets free-tier quotas on one Python web service, one persistent PostgreSQL database, and an optional inference provider. Local use incurs no hosting or API charges. Hosted capacity and availability depend on the providers' current free plans.

1. **GitHub.** Create the intended repository, inspect the files and push the project. Verify that the Actions checks pass. Exclude local DBs, virtual environments and secrets. For a public portfolio, use a public repository and standard GitHub-hosted CI runners within the account's free terms. [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
2. **Neon.** Create a **Free** project and copy its pooled PostgreSQL URL with TLS enabled into the host's secret store. The application translates the standard PostgreSQL URL to the psycopg driver. The first start creates the ticket, handbook revision, review history and reviewer feedback tables. The Postgres service preserves reviews when the app restarts. [Neon pricing](https://neon.com/pricing)
3. **Render.** Connect the GitHub repo using the supplied Blueprint, use its **Free** instance and included domain, and supply `DATABASE_URL`. The blueprint installs only `web-requirements.txt` and starts Uvicorn on the assigned port. Set `PUBLIC_REPO_URL` to the actual repository if you want a GitHub link in the site footer. Free services can sleep when idle. Local filesystem writes on this host are ephemeral. [Render free web services](https://render.com/docs/free)
4. **Groq.** Keep the account on the Free tier. Set `GROQ_MODEL` to a model currently available to the account that supports JSON Object Mode, and set `GROQ_API_KEY` as a server secret. Visitors can use manual drafting when these are absent. A quota or provider error is shown in the editor. [Groq free limits](https://console.groq.com/docs/rate-limits) · [Groq billing](https://console.groq.com/docs/billing-faqs)
5. **Verify.** Check `/api/health`, open the landing page signed out, follow its main CTA and save an approval. Restart the service and reopen the record in the original browser. Test isolation in a fresh browser and one real generated reply with cited evidence. Delete the test ticket. Only then add the actual hosted and repository URLs to this README.
6. **Operate.** Review provider limits before enabling public traffic. Keep free settings, one web worker and bounded model requests. For a failed release, redeploy the last working commit against the same database. For future schema changes, create a backup and a compatible migration before rolling the app forward.

## Portfolio description

**Support Ticket Copilot** combines a four-category text classifier, policy retrieval and optional AI drafting in a browser-based review desk. Reviewers can inspect the supporting passage, revise an answer and persist their decision. On 40 held-out synthetic tickets, retrieval found the expected source in the top three for 37.
