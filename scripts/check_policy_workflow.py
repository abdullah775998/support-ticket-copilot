"""Exercise workspace revisions, feedback and retrieval comparison on disposable SQLite."""
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from check_review_ui import test_server


def check(base):
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.goto(base + "/workspace")
        ticket = "The radio arrived damaged and its tuning dial came loose."
        page.get_by_label("Fictional customer ticket").fill(ticket)
        page.get_by_role("button", name="Analyze and save ticket").click()
        page.wait_for_url("**/workspace/*")
        review = page.url
        page.get_by_label("Reply to customer").fill("Please report the damage within 14 days.")
        page.get_by_role("button", name="Approve reply").click()
        expect(page.get_by_text("Approved", exact=True)).to_be_visible()

        page.get_by_role("link", name="Policy impact report").click()
        original = Path("data/policies/damaged-items.md").read_text(encoding="utf8")
        edited = original.replace("14 calendar", "7 calendar")
        page.get_by_label("Import Markdown file").set_input_files({
            "name": "damaged-items.md", "mimeType": "text/markdown", "buffer": edited.encode()
        })
        expect(page.get_by_label("Document text", exact=False)).to_have_value(edited)
        page.get_by_role("button", name="Preview changes").click()
        expect(page.locator("#preview-diff del")).to_have_text("14")
        expect(page.locator("#preview-diff ins")).to_have_text("7")
        page.get_by_role("button", name="Publish to workspace").click()
        page.get_by_role("link", name=ticket, exact=True).click()
        page.get_by_role("button", name="Refresh evidence for review").click()
        expect(page.get_by_text("Previous review snapshots", exact=False)).to_be_visible()
        expect(page.get_by_label("Reply to customer")).to_have_value("Please report the damage within 14 days.")
        page.get_by_label("Reply to customer").fill("Please report the damage within 7 days.")
        page.get_by_role("button", name="Approve reply").click()
        expect(page.get_by_text("Approved", exact=True)).to_be_visible()

        page.get_by_role("link", name="Record a correction").click()
        page.get_by_label("Correct category").select_option(label="Returns")
        page.get_by_label("Missing policy detail").fill("Check the original packaging.")
        page.get_by_role("button", name="Save correction").click()
        page.get_by_role("button", name="Run comparison").click()
        expect(page.get_by_role("status")).to_contain_text("Eligible corrected tickets: 1")
        assert page.request.get(base + "/api/feedback/export").json()[0]["prediction"] == "Damaged item"

        private = browser.new_page()
        assert private.goto(review).status == 404
        assert private.request.get(base + "/api/feedback/export").json() == []
        private.goto(base + "/policies")
        expect(private.get_by_text("within 14 calendar days", exact=False)).to_be_visible()

        page.goto(base + "/evaluation")
        page.get_by_label("Try a fictional question").fill("I crushed the casing after unboxing the device")
        page.get_by_role("button", name="Compare passages").click()
        expect(page.locator(".rank-grid").first.get_by_role("heading", name="BM25")).to_be_visible()
        for width in (1440, 390, 320):
            page.set_viewport_size({"width": width, "height": 900})
            for path in ("/policy-versions", "/feedback", "/evaluation?query=cracked", review.removeprefix(base), review.removeprefix(base)+"/feedback"):
                page.goto(base + path)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, path)
        browser.close()


if __name__ == "__main__":
    with test_server() as base:
        check(base)
    print("PASS policy upload, preview, publish, impact, refresh, archive, approval, feedback, experiment, isolation, search and responsive layout.")
