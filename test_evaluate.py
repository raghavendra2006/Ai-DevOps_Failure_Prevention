import io
import unittest

import numpy as np
import pandas as pd

from evaluate import calibration, evaluate, select_threshold, split_releases


class OfflineEvaluation(unittest.TestCase):
    def test_chronology_and_group_integrity(self):
        data = pd.read_csv("data.csv").sample(frac=1, random_state=42)
        parts = split_releases(io.StringIO(data.to_csv(index=False)))
        for part, start, stop in zip(parts, (1, 481, 641), (481, 641, 801)):
            self.assertTrue(part.release.is_monotonic_increasing)
            self.assertEqual(set(part.release), set(range(start, stop)))
        expected = data.sort_values(["release", "name"]).reset_index(drop=True)
        pd.testing.assert_frame_equal(pd.concat(parts, ignore_index=True), expected)

    def test_test_labels_cannot_change_selection(self):
        baseline = evaluate()
        data = pd.read_csv("data.csv")
        mask = data.release > 640
        data.loc[mask, "failed"] = 1 - data.loc[mask, "failed"]
        data.loc[mask, "status"] = np.where(data.loc[mask, "failed"], 500, 200)
        changed = evaluate(io.StringIO(data.to_csv(index=False)))
        self.assertEqual(baseline["validation"], changed["validation"])
        self.assertNotEqual(baseline["test"]["f1"], changed["test"]["f1"])
        self.assertEqual(baseline, evaluate())

    def test_highest_optimal_threshold_includes_equal_scores(self):
        self.assertEqual(select_threshold(np.array([0, 1]), np.array([.1, .6])),
                         (.6, 1.0))

    def test_calibration_edges_and_weighting(self):
        report = calibration(np.array([0, 1, 1, 1]), np.array([0., .1, .1, 1.]))
        self.assertEqual([b["count"] for b in report["bins"]], [1, 2, 1])
        self.assertAlmostEqual(report["ece"], .45)
        self.assertAlmostEqual(report["brier"], .405)
