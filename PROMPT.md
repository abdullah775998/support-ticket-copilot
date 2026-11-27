# Three project prompts for Codex

Use the same chat and the Desktop RAG folder. Each block covers an entire milestone, including implementation, verification and handoff. The portfolio website now implements the foundation and experience locally. When continuing this checkout, treat Prompts 1 and 2 as verification and gap-fixing passes. Start with Prompt 3 if the local result is already approved. For a fresh checkout use the prompts in order.

## Prompt 1 — Architecture, persistent API and RAG correctness

```text
Work in the existing Support Ticket Copilot repository. Read AGENTS.md, PROJECT.md and the launch section of README.md. Inspect the source and tests first. Deliver the full foundation gate in this pass. Preserve working code and fill evidenced gaps.

1. Trace a request from web/server.py to TicketEngine.analyze, policy retrieval, the persisted evidence snapshot, the Groq prompt, and citation validation. Use the existing Graphify artifact where useful. Verify dynamic boundaries directly in source. Keep classification separate from retrieval so a wrong label cannot hide a policy.
2. Implement or verify an owner-scoped API for creating, listing, reading and deleting tickets, generating a cited draft, saving an edit and approving a reply. Use a single same-origin service. Check the HTTP contract against the route table in PROJECT.md. Document the cookie and required write header for API consumers.
3. Create an actual durable store with SQLite for local work and PostgreSQL for hosting. Store the exact retrieved text, source IDs, reply provenance, status, timestamps and version. Check that SQLite is used only for local review storage and the portable full-text index on hosted instances. Use transactions and version-conditional mutations. An error must not discard a previous reply.
4. Exercise duplicate submissions, absent evidence, malformed input, missing provider settings, an invalid citation, a quota failure, an edited approval and a concurrent stale save. Test two isolated browser identities. Use fixtures and a disposable database. Bring up a PostgreSQL test service if available or run the configured GitHub CI check when publishing.
Verify owner-private handbook revisions, the impact report, archived approvals, correction export and the independent retraining holdout. Compare both retrieval methods on labeled and outside-policy questions.

5. Run the original offline suite and evaluation as well. Report measured counts, the exact test command, one concrete source-to-reply example, and any database or provider path that remains unverified. Update PROJECT.md and README.md if the implemented contract changed.
```

## Prompt 2 — Landing page, complete visitor journey and design verification

```text
Implement and verify the full public portfolio experience defined in PROJECT.md. Work on the actual FastAPI/Jinja website. Use the working Streamlit prototype as a behavioral reference. Reuse the selected free MotionSites DeepThink reference and the UI UX Pro Max, Design System and Brand guidance in AGENTS.md. Keep the result original, responsive and usable without a model key.

1. Build or inspect the landing page. Put the product name in navigation, show the support problem and outcome in the hero, and place “Open workspace” beside the case-study link. Anchor the hero in a fictional customer quote and a real policy excerpt. Explain the three workflow steps, show measured results with denominators, and link to their limitations. Avoid fabricated testimonials and metrics.
2. Complete the workspace, individual review page, policy library and engineering case study. Every main navigation link and CTA must reach a working destination. Use real API reads and writes. Include readable empty, loading, success, offline and error states. Present sources beside the editor on desktop and before it on mobile.
3. Demonstrate the journey from a selected sample through analysis, evidence, writing or generating a reply, editing, approval, reload and deletion. Confirm what happens when a visitor changes browsers, a draft request fails, or a second tab holds an old revision. Preserve unsaved text on failure. An approved reply must be clearly identified and editable.
4. Apply common visual tokens throughout. Inspect typography, color contrast, button hierarchy, keyboard focus, headings, labels, mobile navigation, wrapping and reduced motion. Verify desktop around 1440px and mobile around 390px in a real browser. Check the tablet and laptop breakpoints, locally bundled fonts, saved-review inbox and anchored handbook contents. Check every route for horizontal overflow. Use screenshot review and fix visible issues before finishing.
   For the landing page, exercise the layered 3D ticket preview, pointer exit, CTA hover, and “How it works” scroll anchor. Verify that section reveals run once, the source link stays clickable, touch users retain normal scrolling, and reduced-motion preferences take effect immediately. Check that the landing content remains readable with JavaScript disabled.
5. Capture actual landing and review screenshots for GitHub and update the README. Re-run targeted browser checks and the Python suite. Return the local website URL and the restart command. Distinguish server-backed behavior, simulated provider responses and any live generation.
```

## Prompt 3 — GitHub, public deployment and portfolio handoff

```text
Prepare and release the implemented portfolio project using the zero-cost runbook in README.md. Work through deployment and verification in one pass when account access allows. Use free plans and the hosts' included addresses. Never put secrets into chat, tracked files, browser scripts, screenshots or logs.

Exercise the policy-change and reviewer feedback workflows in Chrome with `python scripts/check_policy_workflow.py` before release.

1. Inspect the final diff, repository status, ignore rules, screenshot assets, tested dependency pins, CI workflow and Render blueprint. Install the web and test dependencies in a clean Python 3.12 environment. Run the full offline suite and evaluation and check that the README matches the current results. Confirm the public target is web.server:app and the prototype has its own documented entry point.
2. Prepare the intended GitHub repository with a clear description, README screenshots, working relative links, architecture diagram and test instructions. Verify that the staged release omits .local, .venv, credentials, personal data and Graphify caches. Record the actual repository URL once published. Follow the GitHub workflow through both the SQLite and PostgreSQL checks and fix any failures.
3. Deploy app.py to Streamlit Community Cloud on Python 3.12. Set GROQ_MODEL and GROQ_API_KEY from a GroqCloud Free organization in Advanced settings → Secrets. If sign-in, repository selection or secret entry needs me, complete independent checks, identify the exact dashboard action and continue after I finish it. For the full FastAPI website, use the separate free Python host and PostgreSQL runbook in README.md.
4. Open the public Streamlit URL in a signed-out browser and use a fictional sample to generate one cited live reply, edit it and approve it. If the full website is also deployed, check its landing CTA, policy anchors, case study and API health. Verify that a saved review survives a restart and that a fresh browser has a separate workspace. Remove the full site's smoke-test ticket afterward.
5. Update README.md with only verified public URLs and actual measurements. Give me a concise GitHub description and a portfolio card with a title, problem, implementation and one measured result. Report checks passed, free-tier conditions, remaining external blockers, and how to reproduce or roll back the deployment. If an account or free quota is unavailable, leave the local app runnable and identify exactly which public check remains pending.
```
