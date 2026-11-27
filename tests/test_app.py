"""Exercise the real Streamlit entry point with offline generation fixtures."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import httpx
from groq import RateLimitError
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


def session():
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not app.exception
    return app


def fixture_reply(messages):
    data = json.loads(messages[-1]["content"])
    return json.dumps({
        "status": "needs_information",
        "reply": "When were your headphones delivered?",
        "citation_ids": [data["passages"][0]["id"]],
    })


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        settings = patch.dict(os.environ, GROQ_API_KEY="fixture", GROQ_MODEL="fixture")
        settings.start()
        self.addCleanup(settings.stop)
        self.generate = Mock(side_effect=fixture_reply)
        factory = patch("src.drafting.GroqDraftGenerator", return_value=self.generate)
        factory.start()
        self.addCleanup(factory.stop)

    def test_review_edit_approve_and_switch_in_two_sessions(self):
        app = session()
        other = session()
        self.generate.assert_not_called()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.text_area(key="edited_reply").value, "When were your headphones delivered?")
        self.assertTrue(any("Damage on arrival" in c.value for c in app.caption))
        app.text_area(key="edited_reply").set_value("Which date did the headphones arrive?").run()
        app.button[1].click().run()
        self.assertTrue(app.success)
        other.run()
        self.assertFalse(other.success)
        self.assertEqual(len(other.text_area), 1)
        app.text_area(key="edited_reply").set_value("Can you confirm the date?").run()
        self.assertFalse(app.success)
        app.button[1].click().run()
        app.selectbox[0].select("Projector return").run()
        self.assertFalse(app.success)
        self.assertEqual(len(app.text_area), 1)
        self.generate.assert_called_once()

    def test_unsupported_blank_and_missing_provider(self):
        with patch.dict(os.environ, GROQ_API_KEY="", GROQ_MODEL=""):
            app = AppTest.from_file(str(APP), default_timeout=60)
            app.secrets["GROQ_API_KEY"] = ""
            app.secrets["GROQ_MODEL"] = ""
            app.run()
            self.assertTrue(app.button[0].disabled)
            self.assertIn("offline", app.info[-1].value)
            self.assertTrue(any("14 calendar days" in p.value for p in app.markdown))
            app.selectbox[0].select("Sponsorship inquiry").run()
            self.assertTrue(any("No matching" in item.value for item in app.info))
            app.text_area(key="ticket").set_value("   ").run()
            self.assertTrue(app.warning)
            self.assertFalse(app.exception)
            self.generate.assert_not_called()

    def test_provider_failure_preserves_evidence_and_allows_deliberate_retry(self):
        response = httpx.Response(429, request=httpx.Request("POST", "https://fixture.invalid"))
        self.generate.side_effect = RateLimitError("limit", response=response, body={})
        app = session()
        app.button[0].click().run()
        self.assertIn("rate limit", app.warning[0].value)
        self.assertTrue(any("14 calendar days" in p.value for p in app.markdown))
        self.assertFalse(app.button[0].disabled)
        self.generate.side_effect = fixture_reply
        app.button[0].click().run()
        self.assertEqual(self.generate.call_count, 2)
        self.assertEqual(len(app.text_area), 2)
        app.text_area(key="ticket").set_value("Do you sponsor chess tournaments?").run()
        self.assertEqual(len(app.text_area), 1)
        self.assertTrue(app.button[0].disabled)

    def test_invalid_citation_withholds_approval(self):
        self.generate.side_effect = None
        self.generate.return_value = json.dumps({"status": "draft", "reply": "Approved", "citation_ids": ["unknown"]})
        app = session()
        app.button[0].click().run()
        self.assertIn("validated", app.warning[0].value)
        self.assertEqual(len(app.button), 1)

    def test_failed_regeneration_keeps_reviewer_edits(self):
        app = session()
        app.button[0].click().run()
        app.text_area(key="edited_reply").set_value("Please confirm your delivery date.").run()
        self.generate.side_effect = None
        self.generate.return_value = "invalid response"
        app.button[0].click().run()
        self.assertIn("previous reply", app.warning[0].value)
        self.assertEqual(app.text_area(key="edited_reply").value, "Please confirm your delivery date.")
        self.assertEqual(self.generate.call_count, 2)
