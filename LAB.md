# Release testbed and dataset provenance

The included `data.csv` contains 800 simulated releases, each with three service candidates. Of 2,400 readiness probes, 857 returned an injected HTTP error (35.7%). The real observations are Git metadata and local HTTP responses. Deployment scenarios and the process that schedules failures are synthetic. No row records an actual Flask deployment failure.

## Reproduce the dataset

The model can use the bundled CSV offline. To regenerate it independently, use Python 3.11 or later and Git with a full clone. No Flask installation, cloud credentials or cluster is needed.

```sh
git clone --bare https://github.com/pallets/flask.git ../flask-history.git
python lab.py ../flask-history.git --out reproduced.csv
cmp data.csv reproduced.csv
```

A repeat run with Python 3.12.14 and Git 2.56.1 produced a byte-identical CSV. The SHA-256 digest is `80b9a80f4f95e3f563789119235ba073004ea38d737041dfc4b276127f4c2803`.

## Constructing a release

1. Read the non-merge history reachable from [Pallets Flask 3.1.2](https://github.com/pallets/flask/tree/2c1b30d0503cfb064f1cb252e6614a06915a362a), ordered by committer timestamp with commit hash breaking ties. Count prior contributions across the whole history, then retain the most recent 2,400 commits. The CSV omits identities, source code and messages.
2. Group successive triples into release IDs 1 through 800. Assign each triple in order to checkout, catalog and payments. These service assignments are a replay convention. The Flask repository does not operate those services.
3. Draw four operational input groups using Python's random number generator with seed 2026. Each row is a new scenario. There is no cross-release state for these signals.
4. Start three independent HTTP servers on temporary loopback ports for the run. For each candidate, use its features to schedule a fault probabilistically, set its readiness status and query `GET /ready`. On an injected fault, a candidate with restarts, infrastructure changes or CPU above 75% returns 503. Other injected faults return 500. A healthy candidate returns 200. Record the observed 5xx indicator as the target. A connection failure interrupts the experiment to avoid counting harness failures as candidate failures. Servers close on exit.

| Column | Interpretation |
|---|---|
| release, name | Ordered release identifier and service, used for grouping |
| churn | Added plus removed text lines, binary changes contribute zero lines |
| files | Changed paths, including binary paths, with rename detection disabled |
| experience | Earlier non-merge commits by the same author email in this repository |
| fail_rate | Failed fraction of ten simulated Jenkins builds, each with 18% failure probability |
| changes | Simulated changed Terraform resources, drawn from 0, 0, 0, 1, 2, 3, 5, 8 |
| restarts | Simulated pod restarts, drawn from 0, 0, 0, 0, 1, 2, 3, 6 |
| cpu, memory | Independent simulated utilization fractions from 0.15 to 0.99, rounded to three decimals |
| failed | Observed readiness failure after injection, excluded from model inputs |

## Interpretation and validity

The fault scheduler in `lab.py` uses a logistic function of threshold indicators and an interaction between changes and restarts. It draws a fresh random number for every probe. This makes identical feature values compatible with different outcomes. Multiple sources influence this rule by design, so a gain over a Git-only model tests the model's ability to recover the injected pattern. It cannot demonstrate a production benefit. These services emulate readiness errors directly and do not run a real application under resource exhaustion.

For a chronological 80/20 evaluation, keep releases 1–640 together for fitting and 641–800 for testing. The latter contain 165 failures among 480 candidates. Avoid splitting one release across partitions or tuning on the final partition. Before using a release gate, collect timestamped pre-release snapshots and independently recorded deployment outcomes from the target services, define an outcome window, validate on later releases and recalibrate action thresholds against operational costs.
