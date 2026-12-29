# Phase 6 • Final report content

## Abstract

A candidate patch can pass review while the surrounding environment is already degraded. ReleaseLens scores a proposed service batch before release by joining ten features from six sources. Four classifiers and six single-source controls were evaluated on the same chronological split. The testbed used public Flask commit metadata, generated operational payloads and three local HTTP services. On 480 held-out checks the fused XGBoost model achieved precision 0.733, recall 0.462, F1 0.567 and ROC-AUC 0.809. TreeSHAP identified influential features for each candidate. A policy translated probability estimates into proceed, canary or rollback guidance. The study demonstrates feasibility under controlled failures.

## Conclusion

The strongest single-source control by ROC-AUC used Prometheus features and achieved 0.656. Combining the sources improved discrimination in this lab. The highest-ranked service failed in 98 of 127 affected test releases. At the classification threshold Random Forest achieved the best F1 of 0.594. The system provides evidence for prioritizing reviews. The 42 failures in the Proceed group show why operators still need independent safeguards.

## Future scope

1. Collect timestamped snapshots before deployment. Independently label a failed rollout or rollback within a defined window and separate operational incidents from unrelated failures.
2. Hold out later weeks and entire services. Compare performance under varying traffic and class balance. Evaluate calibration and choose action bands on a validation period before testing.
3. Add integration-test and contract compatibility signals. Measure the change in missed failures on cases like release 645.
4. Run a read-only CI pilot with approval records, then consider tightly scoped automation with migration checks and recovery monitoring.

## References

* Pallets. [Flask 3.1.2, pinned Git revision](https://github.com/pallets/flask/tree/2c1b30d0503cfb064f1cb252e6614a06915a362a).
* Kamei et al. (2013). [A Large-Scale Empirical Study of Just-in-Time Quality Assurance](https://doi.org/10.1109/TSE.2012.70).
* Chen and Guestrin (2016). [XGBoost: A Scalable Tree Boosting System](https://doi.org/10.1145/2939672.2939785).
* Lundberg et al. (2020). [From local explanations to global understanding with explainable AI for trees](https://doi.org/10.1038/s42256-019-0138-9).
* [Prometheus HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/), [Jenkins remote access API](https://www.jenkins.io/doc/book/using/remote-access-api/), [Terraform JSON output](https://developer.hashicorp.com/terraform/internals/json-format), [Kubernetes pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).
