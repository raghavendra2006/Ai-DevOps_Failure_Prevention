# Live pre-release snapshot

Run from the project root with Python 3.12 with the root requirements installed, Git, Terraform CLI and kubectl. The command uses the current Kubernetes context. Grant list access to pods and events only in the target namespace. Supply Jenkins job read access and Prometheus query access. Use a trusted config and HTTPS. Redirects are disabled to keep authorization headers on the intended host.

1. Copy [example.json](example.json) to a private path. Add one object per service. Set the repository path relative to the shell directory, the service path relative to its repository and the base to the currently deployed revision. Set head to the candidate commit.
2. From each infrastructure directory run `terraform show -json saved.tfplan > /tmp/checkout-plan.json` on its saved candidate plan. Use a private directory and restrictive file permissions in shared environments. Plans can contain secrets. Point each config entry at its own plan.
3. Set JENKINS_USER and JENKINS_TOKEN for Basic authentication and PROM_TOKEN for bearer authentication through your CI secret store. Omit these for anonymous reads. Check that pod selectors, PromQL labels and container limits match your cluster.
4. Run after candidate build checks and before releasing. With the API running locally, use the following commands.

```sh
python -m collectors /private/services.json > snapshot.json &&
curl --fail-with-body -H 'Content-Type: application/json' --data-binary @snapshot.json http://127.0.0.1:8000/api/predict
```

The collector reads sources sequentially. Pause concurrent deployments to keep the snapshot consistent. Missing telemetry fails the command so a partial batch cannot silently look healthy.

| Signal | Definition |
|---|---|
| Git | Added plus deleted text lines and number of changed paths between revisions. Binary changes count as files only. |
| Developer | Number of earlier service commits by the latest service author's email at the base revision. Email stays local. |
| Jenkins | Fraction of FAILURE or UNSTABLE outcomes among the latest 20 eligible results in the last 30 builds. Excludes aborted and running jobs. |
| Terraform | Count of managed resources with create, update or delete actions. Replacements count once. |
| Kubernetes | Sum of current pod container restart counts. A retained BackOff event matching the pod UID sets a minimum of one for that pod. Counts reset when pods are replaced. |
| Prometheus | Five-minute CPU rate and current memory working set divided by configured limits. Each range query must return one series with four aligned 5-minute samples in [0,1]. The last minus the first measures the 15-minute change. A common end timestamp aligns services. |

These are live feature proxies. Validate their scales against local labeled deployment history and retrain before relying on recommendations. The demo does not make cluster changes. Run `python -m unittest collectors.test_collect` for a temporary Git repository test and fixture-based integration tests. No credentials or running cluster are needed for these tests.
