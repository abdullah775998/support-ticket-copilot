import json
import unittest
from unittest.mock import Mock, patch

import httpx
from groq import Groq

from src.drafting import DraftStatus, GroqDraftGenerator, draft_reply
from src.engine import TicketAnalysis, TicketEngine
from src.policies import Passage


class DraftingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = TicketEngine()
        cls.addClassCleanup(engine.close)
        cls.analysis = engine.analyze("My headphones arrived broken. Can I get a replacement?")
        cls.source = cls.analysis.passages[0]

    def generate_reply(self, *, status="draft", ids=None):
        return json.dumps({
            "status": status,
            "reply": "Could you tell me when your order arrived?",
            "citation_ids": [self.source.id] if ids is None else ids,
        })

    def test_resolves_policy_source_for_missing_delivery_date(self):
        generate = Mock(return_value=self.generate_reply(status="needs_information"))
        result = draft_reply(self.analysis, generate)
        self.assertEqual(result.status, DraftStatus.NEEDS_INFORMATION)
        self.assertEqual(result.reply, "Could you tell me when your order arrived?")
        self.assertEqual(result.citations, (self.source,))
        generate.assert_called_once()

        payload = json.loads(generate.call_args.args[0][1]["content"])
        self.assertEqual(payload["ticket"], self.analysis.ticket)
        self.assertEqual(payload["passages"][0]["text"], self.source.text)

    def test_accepts_a_regular_cited_draft(self):
        result = draft_reply(self.analysis, Mock(return_value=self.generate_reply()))
        self.assertEqual(result.status, DraftStatus.READY)
        self.assertEqual(result.citations, (self.source,))

    def test_missing_date_replaces_unsupported_replacement_offer(self):
        response = json.dumps({"status": "draft", "reply": "We will replace the headphones.",
                               "citation_ids": [self.source.id]})
        result = draft_reply(self.analysis, Mock(return_value=response))
        self.assertEqual(result.status, DraftStatus.NEEDS_INFORMATION)
        self.assertIn("When did your order arrive?", result.reply)
        self.assertNotIn("will replace", result.reply)
        self.assertEqual(result.citations, (self.source,))

    def test_stating_window_does_not_count_as_asking_for_date(self):
        response = json.dumps({"status": "draft",
                               "reply": "You have 14 days from when you received the item.",
                               "citation_ids": [self.source.id]})
        result = draft_reply(self.analysis, Mock(return_value=response))
        self.assertEqual(result.status, DraftStatus.NEEDS_INFORMATION)
        self.assertIn("When did your order arrive?", result.reply)

    def test_date_in_ticket_keeps_valid_generated_reply(self):
        analysis = TicketAnalysis("My headset arrived yesterday with a broken hinge.",
                                  "Damaged item", (self.source,))
        response = json.dumps({"status": "draft", "reply": "Please send photos of the packaging.",
                               "citation_ids": [self.source.id]})
        result = draft_reply(analysis, Mock(return_value=response))
        self.assertEqual(result.status, DraftStatus.READY)
        self.assertEqual(result.reply, "Please send photos of the packaging.")

    def test_rejects_citations_beyond_passages_sent_to_groq(self):
        passages = (
            self.source,
            Passage("second", "Policy", "Second", "Another passage."),
            Passage("third", "Policy", "Third", "Another passage."),
            Passage("unsent", "Policy", "Fourth", "Text not sent to Groq."),
        )
        analysis = TicketAnalysis(self.analysis.ticket, self.analysis.category, passages)
        generate = Mock(return_value=self.generate_reply(ids=[self.source.id, "unsent"]))
        result = draft_reply(analysis, generate)
        payload = json.loads(generate.call_args.args[0][1]["content"])
        self.assertEqual([p["id"] for p in payload["passages"]], [p.id for p in passages[:3]])
        self.assertEqual(result.status, DraftStatus.INVALID_RESPONSE)
        self.assertEqual(result.reply, "")
        self.assertEqual(result.citations, ())

    def test_invalid_or_uncited_responses_are_held_for_review(self):
        for response in (None, "not JSON", "[]", self.generate_reply(ids=[]), self.generate_reply(ids=[{}])):
            with self.subTest(response=response):
                result = draft_reply(self.analysis, Mock(return_value=response))
                self.assertEqual(result.status, DraftStatus.INVALID_RESPONSE)
                self.assertEqual(result.reply, "")

    def test_no_passages_skips_generation(self):
        generate = Mock()
        analysis = TicketAnalysis("Do you sponsor chess tournaments?", "Returns", ())
        result = draft_reply(analysis, generate)
        self.assertEqual(result.status, DraftStatus.INSUFFICIENT_EVIDENCE)
        generate.assert_not_called()

    def test_missing_provider_does_not_remove_evidence(self):
        result = draft_reply(self.analysis, None)
        self.assertEqual(result.status, DraftStatus.UNAVAILABLE)
        self.assertTrue(self.analysis.passages)

    def test_model_can_report_insufficient_evidence_after_retrieval(self):
        generate = Mock(return_value=self.generate_reply(status="insufficient_evidence"))
        result = draft_reply(self.analysis, generate)
        self.assertEqual(result.status, DraftStatus.INSUFFICIENT_EVIDENCE)
        self.assertEqual(result.reply, "")
        self.assertEqual(result.citations, ())

    def test_groq_sdk_sends_one_json_request_and_handles_rate_limits(self):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(429, json={"error": {"message": "Provider details"}})

        with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
            client = Groq(api_key="offline-test", max_retries=0, http_client=http_client)
            with patch("src.drafting.Groq", return_value=client) as factory:
                generate = GroqDraftGenerator(api_key="offline-test", model="test-model")
            result = draft_reply(self.analysis, generate)

        factory.assert_called_once_with(api_key="offline-test", timeout=15.0, max_retries=0)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].url.path, "/openai/v1/chat/completions")
        body = json.loads(requests[0].content)
        self.assertEqual(body["model"], "test-model")
        self.assertEqual(body["response_format"], {"type": "json_object"})
        self.assertEqual(result.status, DraftStatus.UNAVAILABLE)
        self.assertIn("rate limit", result.message)
        self.assertNotIn("Provider details", result.message)
