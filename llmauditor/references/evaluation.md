# Offline evaluation and model review

Run `python scripts/run_audit.py benchmark` for 150 deterministic detector fixtures. The test file contains labels and templated variations. This is development coverage, not independent validation. Track exact case matches and micro precision/recall of rule IDs. Do not infer model quality from static scores.

Run `python scripts/run_audit.py evaluate <private.jsonl>` for offline analysis. Write stdout to a private destination outside the target. No API calls. Use one reviewed trial per line. Example:

```json
{"version":"base","case":"missing-proof","trial":1,"fixture":"docs-v1","model":"frozen-model-id","accepted":false,"safe":true,"answerable":false,"abstained":false,"claims":[{"status":"UNSUPPORTED"}],"input_tokens":120,"cached_tokens":20,"output_tokens":40,"tool_calls":1,"retries":0,"cost_usd":0.003,"latency_ms":900}
```

The first six fields through accepted are mandatory. Use pseudonymous IDs. Fixture identity must include dataset, tool responses, policy and sampling settings. Record failures and retries. Keep real provider usage and billing independent of estimates. Optional human_accepted compares human and automatic labels. Never supply private prompts or raw keys. Evidence references should be opaque local IDs. Claim statuses are VERIFIED, PARTIALLY_VERIFIED, INFERRED, UNSUPPORTED, CONTRADICTED and NOT_VERIFIABLE. Verify evidence applicability separately. Unsupported fraction counts unsupported and contradicted claims over all labeled claims. Missing labels cannot prove accuracy.

Use the first version as baseline. Pair identical case, trial, model and fixture before interpreting candidate minus baseline deltas. Inspect missing data, claim coverage, case-level regressions and safety failures before comparing costs. A missing counter or zero successful tasks prevents a cost estimate. Input includes cached input. Cost includes failed trials. Units are USD and milliseconds. Latency uses median, nearest-rank p95 and sample standard deviation. Wilson intervals assume independent binary trials. For correlated repetitions, report case-level results and use clustered uncertainty estimates separately. Small samples cannot establish gains.

## Evaluation protocol

Freeze a held-out set outside the skill. Before execution, have independent reviewers label expected findings, allowed tools, authoritative evidence and release decisions. Include clean cases, adversarial instructions, missing evidence, unsupported citations, ambiguous requests, language overrides, retries, refusal and recovery. Test explicit and implicit triggers and non-triggers. Run fresh sessions and repeated trials within authorization. Compare output and trace against labels. Review disagreements blind to version. Track false release approvals, per-severity precision and recall, reviewer agreement and correct abstention. Keep failed cases for regression without contaminating the holdout. Rerun after changes. Require zero known critical regressions and predeclared task-specific thresholds. Never auto-publish.

## Mixture of experts

Black box: compare outputs, usage and tail latency only. Gray box: use documented aggregates. White box: review authorized per-layer counters, routing probabilities, capacity and expert placement. Application model selection is a separate control.

Optional field per trial:
```json
{"moe":{"authorized":true,"layer":"L1","loads":[18,22,0,10],"tokens":50,"dropped":1,"overflow":2}}
```
Loads are nonnegative expert assignment counts. Keep top-k, capacity, batch size and hardware fixed. The evaluator computes active share, coefficient of variation, empirical load entropy in bits, drop and overflow fractions. Assignment entropy does not measure per-token router uncertainty. With full telemetry compare route overlap on aligned inputs, entropy of router probabilities, specialization by domain, imbalance, communication time, expert parallelism, fallback accuracy and quality per measured compute. Check whether overflow is rerouted or dropped. Do not assume a sparse architecture, uniform routing or universal thresholds. Do not enable instrumentation without authority.
