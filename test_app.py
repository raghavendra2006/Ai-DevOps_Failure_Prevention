import math
import unittest

from fastapi.testclient import TestClient

from app import action, app, demo

client = TestClient(app)


class ReleaseTests(unittest.TestCase):
    def test_demo(self):
        data = client.get("/api/demo").json()
        response = client.post("/api/predict", json=data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["highest_risk_service"], "checkout")
        rows = response.json()["results"]
        self.assertEqual(rows[0]["name"], "checkout")
        self.assertEqual({r["action"] for r in rows}, {"Proceed", "Canary", "Rollback"})
        self.assertEqual(rows, sorted(rows, key=lambda r: -r["risk"]))
        for row in rows:
            margin = row["base"] + sum(row["shap"].values())
            self.assertAlmostEqual(row["risk"], 1 / (1 + math.exp(-margin)), places=5)
            self.assertEqual(len(row["shap"]), 10)
            self.assertGreaterEqual(row["confidence"], 0.5)

    def test_invalid(self):
        item = demo()["services"][0]
        for batch in (
            [],
            [item, item],
            [dict(item, cpu=1.1)],
            [dict(item, failed=1)],
            [dict(item, files=-1)],
            [dict(item, memory_trend=-0.8)],
            [{}],
        ):
            self.assertEqual(
                client.post("/api/predict", json={"services": batch}).status_code, 422
            )

    def test_policy(self):
        self.assertEqual(
            list(map(action, [0.29, 0.3, 0.69, 0.7])),
            ["Proceed", "Canary", "Canary", "Rollback"],
        )

    def test_evaluation(self):
        rows = client.get("/api/metrics").json()
        self.assertEqual(len(rows), 10)
        for row in rows:
            self.assertEqual(sum(row[k] for k in ("tp", "tn", "fp", "fn")), 480)

    def test_tied_candidates(self):
        candidate = demo()["services"][0]
        body = {"services": [dict(candidate, name=n) for n in ("z", "a")]}
        response = client.post("/api/predict", json=body).json()
        self.assertEqual(response["highest_risk_service"], "a")

    def test_what_if(self):
        body = demo()

        def inventory():
            rows = client.post("/api/predict", json=body).json()["results"]
            return next(r for r in rows if r["name"] == "inventory")

        before = inventory()
        self.assertEqual(before["action"], "Canary")
        body["services"][1]["cpu"] = 0.91
        after = inventory()
        self.assertEqual(after["action"], "Rollback")
        self.assertGreater(after["risk"], before["risk"])
        self.assertEqual(after["main_feature"], "cpu")

    def test_summary(self):
        summary = client.get("/api/summary").json()
        self.assertEqual(
            sum(v["failures"] for v in summary["policy"].values()),
            summary["test_failures"],
        )
        self.assertLessEqual(summary["top_hits"], summary["affected"])

    def test_all_holdout_predictions(self):
        import pandas as pd

        from schema import FEATURES

        held = pd.read_csv("holdout.csv")
        observed = pd.read_csv("data.csv").merge(held, on=["name", "release", "failed"])
        self.assertEqual(len(observed), 480)
        for _, release in observed.groupby("release"):
            payload = {
                "services": release[["name", *FEATURES]].to_dict(orient="records")
            }
            results = client.post("/api/predict", json=payload).json()["results"]
            for row in results:
                score = release[release.name == row["name"]].risk.iloc[0]
                self.assertAlmostEqual(score, row["risk"], places=6)
                self.assertAlmostEqual(
                    max(score, 1 - score), row["confidence"], places=6
                )
                self.assertEqual(
                    row["main_feature"],
                    max(row["shap"], key=lambda k: abs(row["shap"][k])),
                )
                margin = row["base"] + sum(row["shap"].values())
                self.assertAlmostEqual(score, 1 / (1 + math.exp(-margin)), places=5)
