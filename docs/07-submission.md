# Phase 7 • Submission checklist and viva

## Demonstration sequence

* Start the dashboard using the README. Confirm /api/health reports ten features.
* Show the four candidate demo and explain the first row. Change inventory CPU to 91%. Save the edited snapshot.
* Load examples/release-642.json. Reveal the observed result only after explaining the prediction. Repeat with release 645.
* Compare the Git-only and Prometheus-only controls against the fused model. Discuss why the best F1 and ROC-AUC rows differ.
* Show the test results and the source code that separates input features from observed labels.

## Viva questions

**Why use XGBoost when Random Forest has higher F1?** The task prioritizes relative ranking. XGBoost has the strongest ROC-AUC here and native signed feature attribution. For a hard binary alert at the tested cutoff, Random Forest is a reasonable competitor.

**What exactly does failure mean?** The first HTTP readiness request returns 500 or 503 after the testbed installs a candidate. It does not measure every possible failure in a running system.

**Is the model learning a rule written by the experimenter?** The injector uses the signals to vary fault probabilities. A held-out result measures how well the model learns that designed dependency. It cannot establish performance on production failures.

**How do you avoid leakage?** Record the features before injecting faults, reject label fields in API requests, restrict model inputs to ten named columns, keep entire releases together and fit transforms using training rows.

**Can confidence be high when risk is low?** Yes. A 14% failure probability corresponds to 86% success confidence. Calibration still needs independent checks.

**Can a high SHAP value prove causality?** No. It shows how a feature influenced the fitted score. Confirm the suspected failure by testing.

**Why recommend rollback before deployment?** In this interface Rollback is the high-risk band. Block the pending change. Only restore a previous version if the candidate is already live and unhealthy, after checking data compatibility.
