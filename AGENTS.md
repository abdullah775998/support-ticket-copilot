# Working agreements for Support Ticket Copilot

Work in the Desktop RAG project. PROJECT.md defines the portfolio product, routes, data contract and release gates. README.md is the public guide. PROMPT.md groups implementation and verification into three substantial stages. Inspect the actual tree before changing it. The portfolio application is web/server.py. app.py is the earlier Streamlit interface with regression coverage.

## Engineering

- Reuse src/engine.py, src/policies.py, src/classifier.py and src/drafting.py. Classification and search stay available on CPU. Limit model context to the ticket and up to three retrieved passages. Keep Groq behind a replaceable provider. Use offline fixtures in normal tests.
- Keep all private reads and writes owner-scoped. Apply optimistic version checks inside the SQL update. Treat evidence as a snapshot. Repeated creation must be idempotent. Preserve reviewer edits if generation or saving fails.
- Use native HTML and Jinja, shared CSS variables and small same-origin JSON handlers. Keep browser-visible code free of API keys and database URLs. Store personal configuration, reviews, graph outputs and environments outside Git.
- Local development uses SQLite. Hosted persistent data requires PostgreSQL. Coordinate any future schema changes with explicit migrations before changing a populated database. Do not reset a user's database to fix a migration.
- Keep the current three prompts as the primary workflow. Batch independent reads and tests. Skip repeated design catalog searches and semantic indexing when prior references suffice. Make narrow fixes, run the relevant suite, and report measured outcomes.

Keep published handbook revisions scoped to the workspace. Archive the prior evidence and approval when refreshing a ticket. Keep the evaluation explorer reproducible against the bundled corpus, exclude all held-out tickets from feedback training, and report out-of-scope retrieval separately. Exercise changes with `python scripts/check_policy_workflow.py` against its disposable database.

## Design and skill use

| Capability | Role |
| --- | --- |
| MotionSites | Reuse the selected free DeepThink reference for composition and hierarchy. Build original assets and layouts. Avoid premium dependencies. |
| UI UX Pro Max | Review the landing CTA, navigation, form layout, focus and narrow-screen reading order. Verify reduced motion, touch fallback and pointer-exit reset on the 3D preview. Keep scrolling browser-native. Limit pointer lighting and scroll depth to the landing scene on fine pointers. Keep policy targets stable and the evidence before the editor in mobile reading order. |
| Design System / UI Styling | Maintain the shared token layer and reusable navigation, buttons, evidence cards, review editor, empty states and status feedback. Adapt guidance to the existing HTML stack. |
| Brand / Design | Maintain product terminology, factual headlines and screenshot presentation. Base every public performance claim on an actual evaluation. |
| Graphify | Use the existing local graph for the engine. When structural changes warrant it, run a scoped code-only pass over the changed Python package and confirm dynamic calls against source. Keep graph artifacts local. |
| Sites design guidance / browser tools | Use the presentation guidance for the public landing page. Exercise a real browser at desktop and phone widths and inspect screenshots. Deployment target for this GitHub project is its Python web service. |
| Banner Design / Slides | Use when a specific banner or presentation is requested. The GitHub README uses actual product screenshots. |

## Completion standard

Run the offline suite and evaluation. For workflow changes verify a normal review, an empty/unsupported input, owner isolation, a provider failure and a stale tab. For interface changes exercise both screen widths. Mark fixture responses, local database checks, hosted database checks, and live provider calls accurately. Preserve the free plan and report the first concrete external blocker when hosting needs an account or secret.
