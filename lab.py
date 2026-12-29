"""Recreate the release dataset with Python 3.11+ and a local Flask Git clone."""
import argparse
import csv
from collections import Counter
from contextlib import ExitStack, contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from math import exp
from random import Random
import subprocess
from threading import Thread

REV = "2c1b30d0503cfb064f1cb252e6614a06915a362a"
SERVICES = ("checkout", "catalog", "payments")


def history(repo):
    log = subprocess.check_output([
        "git", "-C", repo, "log", "--no-merges", "--no-renames",
        "--numstat", "--format=@%ct %H %ae", REV
    ])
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


class Service(BaseHTTPRequestHandler):
    """A local candidate whose readiness depends on injected fault state."""

    def do_GET(self):
        if self.path != "/ready":
            self.send_error(404)
            return
        self.send_response(self.server.status)
        self.end_headers()

    def log_message(self, *args):
        pass


@contextmanager
def service():
    with HTTPServer(("127.0.0.1", 0), Service) as server:
        server.status = 200
        worker = Thread(target=server.serve_forever, args=(0.05,))
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join()


def scenario(commit, rng):
    churn, files, experience = commit
    fail_rate = sum(rng.random() < 0.18 for _ in range(10)) / 10
    changes = rng.choice([0, 0, 0, 1, 2, 3, 5, 8])
    restarts = rng.choice([0, 0, 0, 0, 1, 2, 3, 6])
    cpu, memory = (round(rng.uniform(.15, .99), 3) for _ in range(2))
    # Independent fault scheduling noise prevents a deterministic target.
    score = (-4.4 + 1.3 * (churn >= 80) + .65 * (files >= 5)
             + .65 * (experience < 4) + 1.95 * (fail_rate >= .3)
             + 1.8 * (changes >= 3) + 1.85 * (restarts >= 2)
             + 1.5 * (cpu >= .75) + 1.4 * (memory >= .8)
             + 1.2 * (changes >= 2 and restarts >= 1))
    status = 200
    if rng.random() < 1 / (1 + exp(-score)):
        status = 503 if restarts or changes or cpu > .75 else 500
    return (*commit, fail_rate, changes, restarts, cpu, memory), status


def run(repo, output):
    commits = history(repo)
    rng = Random(2026)
    with ExitStack() as stack:
        servers = {name: stack.enter_context(service()) for name in SERVICES}
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow("release,name,churn,files,experience,fail_rate,changes,restarts,cpu,memory,failed".split(","))
        for i, commit in enumerate(commits):
            name = SERVICES[i % len(SERVICES)]
            server = servers[name]
            features, server.status = scenario(commit, rng)
            client = HTTPConnection(*server.server_address, timeout=3)
            try:
                client.request("GET", "/ready")
                response = client.getresponse()
                response.read()
                writer.writerow([i // 3 + 1, name, *features, int(response.status >= 500)])
            finally:
                client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="Path to a complete pallets/flask Git clone")
    parser.add_argument("--out", default="data.csv")
    args = parser.parse_args()
    with open(args.out, "w", newline="") as output:
        run(args.repo, output)
