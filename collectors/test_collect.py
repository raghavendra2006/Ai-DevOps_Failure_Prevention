import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from collectors import __main__ as source


def vector(number):
    return {"status": "success", "data": {"resultType": "vector",
            "result": [{"value": [12345, str(number)]}]}}


class Collection(unittest.TestCase):
    def test_candidate(self):
        with TemporaryDirectory() as tmp:
            def git(*args):
                subprocess.run(["git", "-C", tmp, "-c", "user.name=Test",
                                "-c", "user.email=test@example.org", *args], check=True)
            git("init", "-q")
            file = Path(tmp, "service")
            file.write_text("old\n")
            git("add", "service")
            git("commit", "-qm", "base")
            file.write_text("new\nextra\n")
            git("commit", "-qam", "candidate")
            self.assertEqual(source.git_features(tmp, "HEAD~1", "HEAD", "service"),
                             {"files": 1, "churn": 3, "experience": 1})

    def test_bad_sources(self):
        with self.assertRaises(ValueError):
            source.failure_rate({"builds": [{"result": None}]})
        for bad in ("NaN", -1, 1.1):
            with self.assertRaises(ValueError):
                source.utilization(vector(bad))
        with self.assertRaises(ValueError):
            source.restart_signal({"items": []}, {"items": []})

    def test_join(self):
        cfg = json.loads(Path(__file__).with_name("example.json").read_text())[0]
        builds = {"builds": [{"result": r} for r in (None, "ABORTED", "SUCCESS", "FAILURE")]}
        pods = {"items": [{"metadata": {"uid": "one"},
                           "status": {"containerStatuses": [{"restartCount": 3}]}}]}
        events = {"items": [{"reason": "BackOff", "involvedObject": {"uid": "one"}}]}
        plan = {"resource_changes": [{"mode": "managed", "change": {"actions": a}}
                                     for a in (["no-op"], ["delete", "create"])]}
        with TemporaryDirectory() as tmp:
            cfg["plan"] = Path(tmp, "plan.json")
            cfg["plan"].write_text(json.dumps(plan))
            with patch.object(source, "git_features", return_value=dict(churn=5, files=1, experience=2)), \
                 patch.object(source, "command", side_effect=[json.dumps(pods), json.dumps(events)]), \
                 patch.object(source, "fetch", side_effect=[builds, vector(.5), vector(.7)]):
                self.assertEqual(source.collect(cfg), dict(name="checkout", files=1, churn=5,
                                 experience=2, changes=1, restarts=3, fail_rate=.5, cpu=.5, memory=.7))
