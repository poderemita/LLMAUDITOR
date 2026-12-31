## Canonical artifact workflow
Preserve the existing eleven JSON artifacts for compatibility:
`00_inventory -> 01_baseline -> 02_seml_audit -> 03_seml_remediation -> 04_seml_validation -> 05_msh_audit -> 06_msh_remediation -> 07_msh_validation -> 08_regression -> 09_final_benchmark -> 10_public_benchmark`.

`01_baseline` now contains Reliability Preflight. `09_final_benchmark` contains the complete Reliability Profile and Postflight. `10_public_benchmark` contains only sanitized aggregate dimensions.

## Mode behavior
### audit-only
Run the full envelope + SEML + MSH diagnosis. Remediation artifacts remain `SKIPPED_BY_MODE`. Regression is `NOT_APPLICABLE`.

### audit-and-propose
Run the full diagnosis, then create a dependency-aware remediation plan. No mutation. Validation/regression remain pending.

### audit-and-remediate
Freeze baseline fingerprint; finish all pre-change audits; create one remediation queue; apply smallest sufficient authorized changes; maintain change ledger; re-audit from scratch; validate SEML/MSH plus envelope outcomes; run regression; never declare success with new P0/P1 regression.

## Public benchmark
Allowed: anonymized label, aggregate structure, source-count bucket, dimension scores/statuses, SEML/MSH scores, timing buckets, severity counts, regression status, generalized themes.

Forbidden: prompt excerpts, exact paths/file names, proprietary names, credentials, raw private identifiers, private source details, and remediation internals.

## Interpretation limits
This static auditor does not claim to measure model intelligence, live task success, inference cost, or source truthfulness. Those require runtime evals and/or external verification.


## Dependency classification
Targets may declare runtime-generated, external, informational, optional references, and intentional reference-only edges in `config/dependency-contract.json`. Declared non-packaged references are not treated as missing packaged dependencies. This keeps dependency integrity strict without penalizing legitimate runtime artifacts or external tools.


## Context routing contract
Targets may define `config/context-routing.json` with `always_active`, `on_demand`, `historical`, and `excluded` path patterns. Context Efficiency is evaluated on the material that can actually compete for active model attention rather than on the entire stored knowledge estate. Unclassified prompt-like surfaces remain active by default.



## Calibrated interpretation
Review the evidence excerpt and applicability before accepting an automated finding. Distinguish confirmed defects from heuristic candidates, not-applicable controls, and unknown behavior. Prompt brevity, source count, and lexical stage presence alone cannot establish intelligence or reliability. JSON schema syntax, sample inputs, optional references and code extension lists are not executable dependencies or repeated instructions. Mandatory missing local resources, unresolved critical placeholders and real credentials still require attention.

Use `scripts/run_audit.py` as the single skill command entrypoint:

- `python scripts/run_audit.py check` validates the skill's declared JSON and execution invariants, verifies the distribution inventory, and runs the regression suite.
- `python scripts/run_audit.py audit <target> --mode <scope> --output <outside-target>` runs the static reliability audit. The existing legacy form `<target> --mode <scope>` remains supported.
- `python scripts/run_audit.py audit <target> --mode audit-only --profile compact --output <empty-outside-target>` keeps the complete Reliability Envelope + SEML + MSH analysis but writes one `COMPACT_REPORT.json`. This changes report layout only; it removes no analysis phase or safety gate. Compact is prohibited for proposal/remediation modes.
- `python scripts/run_audit.py validate <output>` validates either the eleven-artifact full package or the single compact audit-only report.
- `python scripts/run_audit.py inventory <target> --output <outside-target>` creates a read-only file inventory; this never authorizes deletion.

The framework's `config/defaults.json` is the single skill-owned settings and quality-control JSON. `config/dependency-contract.json` and `config/context-routing.json`, when present, are optional target-specific audit inputs, not alternate skill-controller copies. Detector modules in `scripts/` are internal implementation components; do not create project-local Python helpers or additional skill command controllers. Never write audit output inside the audited target. Validate behavior with representative prompts, captured traces, outcome/process checks and negative controls when runtime evaluation is available; identify unavailable checks explicitly.
