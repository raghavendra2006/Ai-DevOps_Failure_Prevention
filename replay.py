"""Export a pre-deployment snapshot or separately reveal the held-out outcomes."""

import argparse
import csv
import json
from pathlib import Path

from schema import FEATURES, Release


def replay(release, reveal=False):
    with Path("data.csv").open() as f:
        rows = [row for row in csv.DictReader(f) if int(row["release"]) == release]
    if not rows:
        raise ValueError("Unknown release")
    if reveal:
        return {row["name"]: row["outcome"] for row in rows}
    services = [
        {"name": row["name"], **{k: json.loads(row[k]) for k in FEATURES}}
        for row in rows
    ]
    return Release(services=services).model_dump()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=int)
    parser.add_argument(
        "--reveal", action="store_true", help="Show outcomes instead of features"
    )
    args = parser.parse_args()
    print(json.dumps(replay(args.release, args.reveal), indent=2))
