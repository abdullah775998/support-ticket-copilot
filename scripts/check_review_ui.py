"""Exercise the review UI against a disposable local server and a provider-error fixture."""

from contextlib import contextmanager
import os
import socket
from threading import Thread
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import uvicorn

from playwright.sync_api import expect, sync_playwright


def check_review(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.goto(base_url + "/workspace")
        page.get_by_role("button", name="Analyze and save ticket").click()
        page.wait_for_url("**/workspace/*")
        for width in (320, 390, 768, 1024, 1440):
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width

        reply = page.get_by_label("Reply to customer")
        missing_date = page.get_by_role("button", name="Add wording for Delivery date", exact=True)
        missing_date.click()
        expect(reply).to_have_value("When did your order arrive?")
        expect(missing_date).to_have_count(0)
        page.get_by_label("Policy section to check").select_option("damaged-items#damage-after-delivery")
        expect(page.get_by_role("button", name="Add wording for Repair options")).to_be_visible()
        page.get_by_label("Policy section to check").select_option("damaged-items#damage-on-arrival")
        reply.fill("")
        expect(missing_date).to_be_visible()
        message = "Please confirm the delivery date."
        reply.fill(message)
        requests = []

        def quota_error(route):
            requests.append(route.request.method)
            route.fulfill(status=429, json={"detail": "Draft quota reached."})

        page.route("**/api/tickets/*/draft", quota_error)
        generate = page.get_by_role("button", name="Generate draft", exact=True)
        generate.click()
        expect(page.get_by_role("dialog")).to_be_visible()
        page.keyboard.press("Escape")
        expect(generate).to_be_focused()
        generate.click()
        page.get_by_role("button", name="Keep my reply").click()
        expect(reply).to_have_value(message)
        assert not requests

        generate.click()
        page.get_by_role("button", name="Generate new draft").click()
        expect(page.get_by_role("status")).to_have_text("Draft quota reached.")
        expect(reply).to_be_enabled()
        expect(reply).to_have_value(message)
        assert requests == ["POST"]

        page.get_by_role("button", name="Save edit").click()
        expect(page.get_by_text("In review", exact=True)).to_be_visible()
        page.get_by_role("button", name="Approve reply").click()
        expect(page.get_by_text("Approved", exact=True)).to_be_visible()
        page.reload()
        expect(reply).to_have_value(message)
        page.get_by_text("Delete this ticket", exact=True).click()
        page.get_by_role("button", name="Confirm deletion").click()
        expect(page.get_by_text("Your first ticket", exact=False)).to_be_visible()
        page.goto(base_url + "/evaluation")
        page.get_by_label("Category", exact=True).select_option("Damaged item")
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Apply filters").click()
        expect(page.locator(".eval-ticket")).to_have_count(3)
        page.set_viewport_size({"width": 320, "height": 800})
        page.locator(".eval-ticket summary").first.click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        browser.close()


@contextmanager
def test_server():
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    with TemporaryDirectory() as directory, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        database = (Path(directory) / "reviews.sqlite3").as_posix()
        with patch.dict(os.environ, DATABASE_URL="sqlite:///" + database,
                        GROQ_API_KEY="fixture", GROQ_MODEL="fixture"):
            server = uvicorn.Server(uvicorn.Config("web.server:app", log_level="error"))
            worker = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            worker.start()
            try:
                deadline = time.monotonic() + 60
                while not server.started:
                    if not worker.is_alive() or time.monotonic() >= deadline:
                        raise RuntimeError("Test server failed to start.")
                    time.sleep(0.1)
                yield f"http://127.0.0.1:{port}"
            finally:
                server.should_exit = True
                worker.join(15)
                if worker.is_alive():
                    raise RuntimeError("Test server failed to stop.")


if __name__ == "__main__":
    with test_server() as url:
        check_review(url)
    print("PASS review widths, dialog cancellation, error recovery, save, approval, reload and deletion.")
