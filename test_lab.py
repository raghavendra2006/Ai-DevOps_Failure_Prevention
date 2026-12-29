import io
import json
import unittest

import pandas as pd

from lab import probe, run, service
from schema import FEATURES
from train import load_split


class Experiment(unittest.TestCase):
    def test_probe(self):
        valid = json.dumps({"contract": "test-v1", "demand": [0.3, 0.2]})
        with service("test") as server:
            self.assertEqual(probe(server, valid, False), (200, "ready"))
            self.assertEqual(probe(server, "{", False), (500, "invalid-config"))
            self.assertEqual(probe(server, valid, True), (503, "missing-schema"))
            self.assertEqual(
                probe(server, valid.replace("v1", "v2"), False),
                (500, "incompatible-contract"),
            )
            self.assertEqual(
                probe(server, valid.replace("0.3", "1.3"), False),
                (503, "capacity-exceeded"),
            )

    def test_replay_prefix(self):
        commits = pd.read_csv("git_history.csv").iloc[:12].values.tolist()
        result = io.StringIO()
        run(commits, result)
        result.seek(0)
        pd.testing.assert_frame_equal(
            pd.read_csv(result), pd.read_csv("data.csv").iloc[:12]
        )

    def test_no_leakage(self):
        train, test = load_split("data.csv")
        self.assertLess(train.release.max(), test.release.min())
        self.assertEqual(len(train), 1920)
        self.assertFalse(
            set(FEATURES).intersection(
                {"status", "outcome", "failed", "name", "release"}
            )
        )

    def test_bad_label(self):
        data = pd.read_csv("data.csv")
        data.loc[0, "failed"] = 1 - data.loc[0, "failed"]
        with self.assertRaises(ValueError):
            load_split(io.StringIO(data.to_csv(index=False)))
