import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from web.server import app

HEADERS = {"X-Review-Request": "1"}


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        database = (
            os.getenv("TEST_DATABASE_URL")
            or "sqlite:///" + (Path(directory.name) / "test.sqlite3").as_posix()
        )
        self.enterContext(
            patch.dict(
                os.environ, DATABASE_URL=database, GROQ_API_KEY="", GROQ_MODEL=""
            )
        )
        self.client = self.enterContext(TestClient(app, headers=HEADERS))
        self.client.get("/workspace")

    def make(self):
        body = {
            "id": str(uuid4()),
            "ticket": "My headphones arrived broken. Can I get a replacement?",
        }
        self.assertEqual(self.client.post("/api/tickets", json=body).status_code, 201)
        self.assertEqual(self.client.post("/api/tickets", json=body).status_code, 201)
        self.assertEqual(len(self.client.get("/api/tickets").json()), 1)
        return "/api/tickets/" + body["id"]

    def test_pages_and_evidence(self):
        for path in [
            "/",
            "/workspace",
            "/policies",
            "/case-study",
            "/docs",
            "/api/health",
            "/assets/site.css",
        ]:
            self.assertEqual(self.client.get(path).status_code, 200, path)
        path = self.make()
        record = self.client.get(path).json()
        self.assertEqual(record["evidence"][0]["id"], "damaged-items#damage-on-arrival")
        self.assertIn(
            "Damage on arrival", self.client.get("/workspace/" + record["id"]).text
        )

    def test_persistence_conflict_reopen_and_delete(self):
        path = self.make()
        for n, approve in [(1, True), (2, False)]:
            resp = self.client.put(
                path + "/reply",
                json={
                    "reply": "Please confirm the delivery date.",
                    "version": n,
                    "approve": approve,
                },
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(
                self.client.get(path).json()["status"],
                "Approved" if approve else "In review",
            )
        self.assertEqual(
            self.client.put(
                path + "/reply", json={"version": 1, "reply": "stale"}
            ).status_code,
            409,
        )
        self.assertEqual(
            self.client.post(path + "/draft", json={"version": 3}).status_code, 503
        )
        self.assertEqual(self.client.get(path).json()["version"], 3)
        self.assertEqual(
            self.client.request("DELETE", path, json={"version": 3}).status_code, 204
        )
        self.assertEqual(self.client.get(path).status_code, 404)

    def test_independent_owners(self):
        path = self.make()
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/api/tickets").json(), [])
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(
            self.client.put(
                path + "/reply", json={"version": 1, "reply": "hello"}
            ).status_code,
            404,
        )

    def test_policy_revision_impact_refresh_and_workspace_isolation(self):
        path = self.make()
        ticket_id = path.split("/")[-1]
        self.client.put(path + "/reply", json={"version": 1, "reply": "The window is 14 days.", "approve": True})
        source = Path("data/policies/damaged-items.md").read_text(encoding="utf8")
        change = {"version": 1, "document": "damaged-items", "markdown": source.replace("14 calendar", "7 calendar")}
        preview = self.client.post("/api/policies/preview", json=change)
        self.assertEqual(preview.status_code, 200)
        self.assertIn(["del", "14"], preview.json()["changes"][0]["chunks"])
        self.assertEqual(self.client.post("/api/policies/publish", json=change).status_code, 200)
        self.assertEqual(self.client.post("/api/policies/publish", json=change).status_code, 409)
        self.assertIn("Retrieved evidence changed", self.client.get("/policy-versions").text)
        self.assertIn("7 calendar days", self.client.get("/policies").text)
        self.assertIn("14 calendar days", self.client.get(path).json()["evidence"][0]["text"])
        self.assertEqual(self.client.post(path+"/refresh", json={"version":1,"handbook_version":2}).status_code,409)
        self.assertEqual(self.client.post(path+"/refresh", json={"version":2,"handbook_version":2}).status_code,200)
        current = self.client.get(path).json()
        self.assertEqual(current["status"], "In review")
        self.assertIn("7 calendar days", current["evidence"][0]["text"])
        self.assertEqual(current["reply"], "The window is 14 days.")
        review = self.client.get("/workspace/" + ticket_id).text
        self.assertIn("Previous review snapshots (1)", review)
        self.assertIn("Revision 2 · Approved", review)
        self.assertNotIn("Retrieved evidence changed", self.client.get("/policy-versions").text)
        self.client.cookies.clear()
        self.assertNotIn("7 calendar days", self.client.get("/policies").text)
        self.assertEqual(self.client.post(path+"/refresh",json={"version":3,"handbook_version":2}).status_code,404)

    def test_feedback_experiment_export_and_cleanup(self):
        path = self.make()
        # A deliberately different label exercises correction recording, not label quality.
        correction = {"version":1,"correct_category":"Returns","missing_detail":"Delivery date","correct_source":"outside-policy"}
        self.assertEqual(self.client.post(path+"/feedback",json=correction).status_code,200)
        self.assertEqual(self.client.post(path+"/feedback",json=correction).status_code,409)
        records = self.client.get("/api/feedback/export").json()
        self.assertEqual(records[0]["prediction"], "Damaged item")
        self.assertEqual(records[0]["correct_category"], "Returns")
        result = self.client.post("/api/feedback/experiment").json()
        self.assertEqual(result["total"],16)
        self.assertEqual(result["corrections"],0)  # bundled evaluation example is excluded
        self.client.request("DELETE",path,json={"version":2})
        self.assertEqual(self.client.get("/api/feedback/export").json(),[])
    def test_groq_citation_snapshot(self):
        path = self.make()
        import json

        def generate(messages):
            passage = json.loads(messages[-1]["content"])["passages"][0]
            return json.dumps(
                {
                    "status": "needs_information",
                    "reply": "When was the order delivered?",
                    "citation_ids": [passage["id"]],
                }
            )

        with patch(
            "web.server.GroqDraftGenerator.from_environment", return_value=generate
        ):
            self.assertEqual(
                self.client.post(path + "/draft", json={"version": 1}).status_code, 200
            )
        row = self.client.get(path).json()
        self.assertEqual(row["origin"], "generated")
        self.assertEqual(row["citations"], [row["evidence"][0]["id"]])
