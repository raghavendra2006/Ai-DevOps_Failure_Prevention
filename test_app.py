import math
import unittest
from fastapi.testclient import TestClient
from app import app, action, demo

client = TestClient(app)


class ReleaseTests(unittest.TestCase):
    def test_demo(self):
        data = client.get("/api/demo").json()
        response = client.post("/api/predict", json=data)
        self.assertEqual(response.status_code, 200)
        rows = response.json()["results"]
        self.assertEqual(rows[0]["name"], "checkout")
        self.assertEqual({r["action"] for r in rows}, {"Proceed", "Canary", "Rollback"})
        self.assertEqual(rows, sorted(rows, key=lambda r: -r["risk"]))
        for row in rows:
            margin = row["base"] + sum(row["shap"].values())
            self.assertAlmostEqual(row["risk"], 1/(1+math.exp(-margin)), places=5)
            self.assertEqual(len(row["shap"]), 8)
            self.assertGreaterEqual(row["confidence"], .5)

    def test_invalid(self):
        item = demo()["services"][0]
        for batch in ([], [item, item], [dict(item, cpu=1.1)], [dict(item, failed=1)],
                      [dict(item, files=-1)], [{}]):
            self.assertEqual(client.post("/api/predict", json={"services": batch}).status_code, 422)

    def test_policy(self):
        self.assertEqual(list(map(action, [.29, .3, .69, .7])), ["Proceed", "Canary", "Canary", "Rollback"])

    def test_evaluation(self):
        rows = client.get("/api/metrics").json()
        self.assertEqual(len(rows), 10)
        for row in rows:
            self.assertEqual(sum(row[k] for k in ("tp", "tn", "fp", "fn")), 480)
