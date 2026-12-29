"""Read trusted local CI configuration and emit a pre-deployment service batch."""

import argparse
import base64
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, params, auth=None):
    parsed = urlsplit(url)
    if parsed.scheme not in ("https", "http") or parsed.username is not None:
        raise ValueError("Use HTTP(S) URLs without embedded credentials")
    if (
        auth
        and parsed.scheme != "https"
        and parsed.hostname not in ("localhost", "127.0.0.1")
    ):
        raise ValueError("Remote authenticated endpoints require TLS")
    request = Request(url + "?" + urlencode(params))
    if auth:
        request.add_header("Authorization", auth)
    with build_opener(NoRedirect()).open(request, timeout=15) as response:
        return json.load(response)


def command(*args):
    return subprocess.check_output(args, text=True, timeout=45)


def git_features(repo, base, head, path):
    def git(*args):
        return command("git", "-C", repo, "--literal-pathspecs", *args)

    def commit(ref):
        return git(
            "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"
        ).strip()

    before, after = commit(base), commit(head)
    stats = git("diff", "--no-ext-diff", "--numstat", before, after, "--", path)
    lines = stats.splitlines()
    churn = sum(int(n) for line in lines for n in line.split("\t")[:2] if n != "-")
    author = git("log", "-1", "--format=%ae", after, "--", path).strip()
    if not author:
        raise ValueError(f"No Git history for {path}")
    history = git("log", "--format=%ae", before, "--", path)
    return {
        "churn": churn,
        "files": len(lines),
        "experience": history.splitlines().count(author),
    }


def failure_rate(history):
    completed = [
        b["result"]
        for b in history["builds"]
        if b["result"] in ("SUCCESS", "FAILURE", "UNSTABLE")
    ][:20]
    if not completed:
        raise ValueError("No completed Jenkins builds")
    return (len(completed) - completed.count("SUCCESS")) / len(completed)


def changes(plan):
    return sum(
        bool(set(r["change"]["actions"]) & {"create", "delete", "update"})
        for r in plan["resource_changes"]
        if r["mode"] == "managed"
    )


def restart_signal(pods, events):
    if not pods["items"]:
        raise ValueError("No pods matched the service selector")
    total = 0
    for pod in pods["items"]:
        uid = pod["metadata"]["uid"]
        statuses = pod["status"].get("containerStatuses", [])
        observed = sum(c["restartCount"] for c in statuses)
        # A BackOff event is evidence of restart trouble, not a restart count.
        warning = any(
            e.get("reason") == "BackOff" and e["involvedObject"].get("uid") == uid
            for e in events["items"]
        )
        if not statuses and not warning:
            raise ValueError("Pod has no restart telemetry")
        total += max(observed, int(warning))
    return total


def trend(response, end):
    """Return latest level and signed change across a complete 15-minute window."""
    if response["status"] != "success" or response["data"]["resultType"] != "matrix":
        raise ValueError("Prometheus range matrix required")
    (result,) = response["data"]["result"]
    samples = result["values"]
    if [float(t) for t, _ in samples] != [end - 900, end - 600, end - 300, end]:
        raise ValueError("Expected four aligned Prometheus points, five minutes apart")
    levels = [float(value) for _, value in samples]
    if not all(0 <= v <= 1 for v in levels):
        raise ValueError("Utilization must be a finite fraction")
    return levels[-1], round(levels[-1] - levels[0], 10)


def operational(builds, plan, pods, events, metrics, end):
    result = {
        "fail_rate": failure_rate(builds),
        "changes": changes(plan),
        "restarts": restart_signal(pods, events),
    }
    for key in ("cpu", "memory"):
        result[key], result[key + "_trend"] = trend(metrics[key], end)
    return result


def collect(cfg, end):
    out = git_features(cfg["repo"], cfg["base"], cfg["head"], cfg["path"])
    auth = None
    if "JENKINS_TOKEN" in os.environ:
        pair = os.environ["JENKINS_USER"] + ":" + os.environ["JENKINS_TOKEN"]
        auth = "Basic " + base64.b64encode(pair.encode()).decode()
    builds = fetch(
        cfg["job"].rstrip("/") + "/api/json", {"tree": "builds[result]{0,30}"}, auth
    )
    with Path(cfg["plan"]).open() as f:
        plan = json.load(f)
    kube = ["kubectl", "--namespace", cfg["namespace"], "get"]
    pods = json.loads(command(*kube, "pods", "-l", cfg["selector"], "-o", "json"))
    events = json.loads(
        command(
            *kube,
            "events",
            "--field-selector",
            "involvedObject.kind=Pod,reason=BackOff",
            "-o",
            "json",
        )
    )
    auth = "Bearer " + os.environ["PROM_TOKEN"] if "PROM_TOKEN" in os.environ else None
    metrics = {
        key: fetch(
            cfg["prometheus"].rstrip("/") + "/api/v1/query_range",
            {"query": cfg[key], "start": end - 900, "end": end, "step": 300},
            auth,
        )
        for key in ("cpu", "memory")
    }
    return dict(
        name=cfg["name"], **out, **operational(builds, plan, pods, events, metrics, end)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    configs = json.loads(parser.parse_args().config.read_text())
    if not configs or len({c["name"] for c in configs}) != len(configs):
        parser.error("Expected a nonempty array with unique service names")
    from schema import Release

    end = int(time.time())
    print(
        Release(services=[collect(c, end) for c in configs]).model_dump_json(indent=2)
    )
