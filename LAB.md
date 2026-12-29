# Phase 2 • Data design and testbed

A row represents one candidate service in a simulated release. The release ID groups three candidates. The target records the first readiness result after startup. All ten inputs exist before fault injection. The replay produces no real-world incident labels.

## Reproduce offline

After installing the Python dependencies, run from the project root.

```sh
python lab.py --out reproduced.csv
python -c "from pathlib import Path as P; assert P('data.csv').read_bytes() == P('reproduced.csv').read_bytes()"
```

Python 3.12, seed 2026. Bundled git_history.csv contains the three extracted Git and developer features. To re-extract them from the public source, use Git and a full clone. This refreshes git_history.csv.

```sh
git clone --bare https://github.com/pallets/flask.git ../flask-history.git
python lab.py --repo ../flask-history.git --out reproduced.csv
```

[Flask 3.1.2](https://github.com/pallets/flask/tree/2c1b30d0503cfb064f1cb252e6614a06915a362a) anchors the replay. Sort non-merge commits by committer time and use SHA to break ties. Count earlier commits from the same author email across the entire history, then retain the last 2,400 changes. The export excludes author identifiers, messages and source code. Assign triples to checkout, catalog and payments in order. These service assignments are fictional.

## Schema

| Column | Type and units | Meaning |
|---|---|---|
| release | Positive integer | Grouping and time order only |
| name | String | Candidate identity only |
| churn | Non-negative integer | Added plus deleted text lines, binary diffs contribute zero |
| files | Non-negative integer | Paths touched, including binary changes |
| experience | Non-negative integer | Earlier commits by author |
| fail_rate | Fraction 0–1 | Failed or unstable builds among up to 20 eligible recent results |
| changes | Non-negative integer | Managed Terraform resources changing, replacements counted once |
| restarts | Non-negative integer | Pod restart sum with a floor of one for a pod with a matching BackOff event |
| cpu, memory | Fractions 0–1 | Most recent resource use divided by configured limits |
| cpu_trend, memory_trend | Signed fractions −1 to 1 | Level now minus level 15 minutes earlier. A value of 0.12 means +12 percentage points |
| status | HTTP code | Observed 200, 500 or 503, audit only |
| outcome | String | Readiness response reason, audit only |
| failed | Binary target | 1 for a 5xx response, 0 for 200 |

A sample from release 642 is below. The matching API input is [release-642.json](examples/release-642.json). The client never sends the last three columns or the release ID.

```csv
release,name,churn,files,experience,fail_rate,changes,restarts,cpu,memory,cpu_trend,memory_trend,status,outcome,failed
642,catalog,34,5,478,0.0,3,1,0.871,0.768,0.337,0.106,503,capacity-exceeded,1
```

## Operational replay and labels

No joined production history was supplied. The four operational sources use controlled payloads shaped like Jenkins, Terraform, Kubernetes and Prometheus responses. Both the lab and the live collector call the same operational feature extractors. Each candidate is a separate trial. The replay does not reconstruct continuous Jenkins history.

* A latent build instability state raises the chance of failed builds and restart trouble. Each history contains 20 completed builds. Plans vary from zero to eight managed updates. Pods with trouble can emit a BackOff event.
* CPU and memory share a load factor and a rising-load state. Four noisy readings spaced five simulated minutes apart form each series. The collector validates all four timestamps and levels before computing the signed endpoint change.
* The lab freezes the snapshot, then draws independent faults conditional on the candidate. Larger changes and unstable builds increase the chance of a contract mismatch. Infrastructure churn increases the chance of malformed JSON. Recent restarts increase the probability of a missing table. Startup demand combines recent level, 60% of the measured trend and random overhead. See the explicit probabilities in lab.py, function inject.
* Three independent loopback HTTP services run the same readiness handler with distinct expected contracts and SQLite databases. Each probe parses configuration, queries the database, compares the version and checks modeled demand against capacity. Only the first observed fault counts. A transport error aborts the experiment.

| Probe result | Checks |
|---|---:|
| Ready, 200 | 1,541 |
| Malformed configuration, 500 | 281 |
| Contract mismatch, 500 | 245 |
| Simulated overload, 503 | 179 |
| Missing database schema, 503 | 154 |

The handlers run real JSON and SQL operations. Resource exhaustion is a budget check. Synthetic injection explicitly uses several features, so multi-source gains demonstrate learning the controlled pattern. Real deployment performance requires separate measurements.

## Preprocessing

1. Reject missing fields, duplicate release/service pairs, invalid counts, impossible start levels, inconsistent status labels and non-binary targets. Reject incomplete live snapshots. No zero-filling.
2. Sort by release and service, reserve the latest 20% of whole releases, require both classes on each side.
3. Select only the explicit allowlist in schema.py. Fit StandardScaler inside the logistic and neural pipelines using the training partition. Trees consume the original units. No resampling or normalization across the holdout.
4. At inference, use identical ordered features and validate the saved model names. Never supply post-release information.
