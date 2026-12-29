"""Replay anonymized Git statistics through local HTTP readiness services."""

import argparse
import csv
import json
import sqlite3
import subprocess
from collections import Counter
from contextlib import ExitStack, contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from random import Random
from threading import Thread

from collectors.__main__ import operational
from schema import FEATURES, Service

REV = "2c1b30d0503cfb064f1cb252e6614a06915a362a"
SERVICES = ("checkout", "catalog", "payments")


def history(repo):
    log = subprocess.check_output(
        [
            "git",
            "-C",
            repo,
            "log",
            "--no-merges",
            "--no-renames",
            "--numstat",
            "--format=@%ct %H %ae",
            REV,
        ]
    )
    commits = []
    for line in log.splitlines():
        if line.startswith(b"@"):
            timestamp, sha, author = line[1:].split(b" ", 2)
            commits.append([int(timestamp), sha, author, 0, 0])
        elif line:
            added, removed, _ = line.split(b"\t", 2)
            commits[-1][3] += sum(int(n) for n in (added, removed) if n.isdigit())
            commits[-1][4] += 1
    counts = Counter()
    rows = []
    for _, _, author, churn, files in sorted(commits):
        rows.append((churn, files, counts[author]))
        counts[author] += 1
    if len(rows) < 2400:
        raise ValueError("Use a full clone of the Flask repository")
    return rows[-2400:]


class Handler(BaseHTTPRequestHandler):
    """Run startup checks against a candidate configuration and a local datastore."""

    def do_GET(self):
        if self.path != "/ready":
            self.send_error(404)
            return
        try:
            state = json.loads(self.server.config)
            self.server.db.execute("SELECT version FROM metadata").fetchone()
            if state["contract"] != self.server.contract:
                self.reply(500, "incompatible-contract")
            elif max(state["demand"]) > 1:
                self.reply(503, "capacity-exceeded")
            else:
                self.reply(200, "ready")
        except json.JSONDecodeError:
            self.reply(500, "invalid-config")
        except sqlite3.OperationalError:
            self.reply(503, "missing-schema")

    def reply(self, status, message):
        self.send_response(status)
        self.end_headers()
        self.wfile.write(message.encode())

    def log_message(self, *args):
        pass


@contextmanager
def service(name):
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.contract = name + "-v1"
        # Only one probe at a time. The main thread sets up each trial before the request.
        server.db = sqlite3.connect(":memory:", check_same_thread=False)
        worker = Thread(target=server.serve_forever, args=(0.05,))
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join()
            server.db.close()


def probe(server, config, missing_schema):
    server.config = config
    server.db.execute("DROP TABLE IF EXISTS metadata")
    if not missing_schema:
        server.db.execute("CREATE TABLE metadata(version INTEGER)")
    client = HTTPConnection(*server.server_address, timeout=3)
    try:
        client.request("GET", "/ready")
        response = client.getresponse()
        return response.status, response.read().decode()
    finally:
        client.close()


def series(rng, load, ramp):
    start = rng.uniform(0.16, 0.48) + 0.31 * load
    slope = rng.uniform(-0.20, 0.20) + 0.14 * ramp
    values = [
        [
            i * 300,
            round(
                min(0.99, max(0.05, start + slope * i / 3 + rng.uniform(-0.03, 0.03))),
                3,
            ),
        ]
        for i in range(4)
    ]
    return {
        "status": "success",
        "data": {"resultType": "matrix", "result": [{"values": values}]},
    }


def scenario(commit, name, rng):
    """Simulate upstream payloads without using the future outcome."""
    churn, files, experience = commit
    unstable = rng.random() < 0.23
    load = rng.random()
    ramp = rng.random() < 0.3
    builds = {
        "builds": [
            {
                "result": "FAILURE"
                if rng.random() < (0.41 if unstable else 0.065)
                else "SUCCESS"
            }
            for _ in range(20)
        ]
    }
    plan = {
        "resource_changes": [
            {"mode": "managed", "change": {"actions": ["update"]}}
            for _ in range(rng.choice([0, 0, 0, 1, 1, 2, 3, 5, 8]))
        ]
    }
    unhealthy = rng.random() < (0.32 if unstable else 0.12)
    restarts = rng.choice([1, 2, 3, 6]) if unhealthy else rng.choice([0, 0, 0, 1])
    pods = {
        "items": [
            {
                "metadata": {"uid": name},
                "status": {"containerStatuses": [{"restartCount": restarts}]},
            }
        ]
    }
    events = {
        "items": [{"reason": "BackOff", "involvedObject": {"uid": name}}]
        if unhealthy
        else []
    }
    metrics = {k: series(rng, load, ramp) for k in ("cpu", "memory")}
    return Service(
        name=name,
        churn=churn,
        files=files,
        experience=experience,
        **operational(builds, plan, pods, events, metrics, 900),
    )


def inject(candidate, rng):
    """Fault scheduling is stochastic. No HTTP code is selected here."""
    s = candidate
    contract_error = rng.random() < (
        0.015
        + 0.18 * (s.churn >= 80)
        + 0.10 * (s.files >= 5)
        + 0.04 * (s.experience < 4)
        + 0.32 * (s.fail_rate >= 0.3)
    )
    invalid_config = rng.random() < (
        0.045 * s.changes + 0.17 * (s.changes >= 3 and s.restarts > 0)
    )
    missing_schema = rng.random() < (
        0.01 + 0.35 * (s.restarts >= 2) + 0.09 * (s.fail_rate >= 0.25)
    )
    # Startup has variable overhead. A rising load can exhaust remaining headroom.
    demand = [
        getattr(s, key) + 0.6 * getattr(s, key + "_trend") + rng.uniform(-0.08, 0.18)
        for key in ("cpu", "memory")
    ]
    config = {
        "contract": s.name + ("-v2" if contract_error else "-v1"),
        "demand": demand,
    }
    return ("{" if invalid_config else json.dumps(config)), missing_schema


def run(commits, output, seed=2026):
    rng = Random(seed)
    with ExitStack() as stack:
        servers = {n: stack.enter_context(service(n)) for n in SERVICES}
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(["release", "name", *FEATURES, "status", "outcome", "failed"])
        for i, commit in enumerate(commits):
            name = SERVICES[i % len(SERVICES)]
            candidate = scenario(commit, name, rng)
            status, outcome = probe(servers[name], *inject(candidate, rng))
            writer.writerow(
                [
                    i // len(SERVICES) + 1,
                    name,
                    *(getattr(candidate, k) for k in FEATURES),
                    status,
                    outcome,
                    int(status >= 500),
                ]
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo", help="Full Flask clone to refresh the anonymized replay input"
    )
    parser.add_argument("--out", default="data.csv")
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    source = Path("git_history.csv")
    if args.repo:
        with source.open("w", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["churn", "files", "experience"])
            writer.writerows(history(args.repo))
    with source.open() as f:
        rows = [tuple(map(int, values)) for values in list(csv.reader(f))[1:]]
    with open(args.out, "w", newline="") as output:
        run(rows, output, args.seed)
