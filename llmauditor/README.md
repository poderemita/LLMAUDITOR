![LLMAUDITOR](assets/logo.svg)

# LLMAUDITOR 3.0

US English by default. Example cross-platform review from Codex: append `--host codex --standard gemini --standard claude --standard opencode` to the audit command. See [review controls](references/platforms.md).

`llmauditor` audits already-developed prompt, agent, skill, workflow, policy, and mixed LLM systems using the **LLM Reliability Engineering Framework**.

## Architecture

### Reliability Preconditions
- Project Intent Maturity (PIM)
- Context Efficiency (CE)
- Authority Quality (AQ)
- Structural Reliability baseline

### Core methodologies
- **SEML — Sequential Event Memory Loop**
- **MSH — Modular Stochastic Hardening**

### Reliability Outcomes
- Testability
- Delivery Integrity

The final Reliability Profile reports eight dimensions with **score + gate status**. Scores are descriptive. A BLOCKING gate cannot be averaged away.

## Execution scope

Use `scripts/run_audit.py` as the single skill command entrypoint. Its `check`, `audit`, `validate`, `inventory`, `benchmark`, and `evaluate` commands route to the skill's existing modules. The CLI requires `--mode` to record a reproducible audit run. The assistant selects audit-only for diagnosis, audit-and-propose for suggestions, or audit-and-remediate for explicitly authorized corrections. Ask only if the requested scope remains unclear; literal token repetition is not a prerequisite for a clear request. All artifact reports remain static evidence requiring interpretation.

## Quick start
```bash
python scripts/run_audit.py audit ./my-system --mode audit-only --output ./audit-output
```
Optional project brief for PIM:
```bash
python scripts/run_audit.py audit ./my-system --mode audit-only --project-brief ./brief.md --output ./audit-output
```
Proposal only:
```bash
python scripts/run_audit.py audit ./my-system --mode audit-and-propose --output ./audit-output
```
Post-change validation:
```bash
python scripts/run_audit.py audit ./before --mode audit-and-remediate --post-target ./after --output ./audit-output
```

## Important measurement rules
- Raw source count never directly raises Authority Quality.
- PIM measures the project definition that was externalized, not user intelligence/expertise.
- Context Efficiency rewards decision-relevant signal, not arbitrary token minimization.
- Structural Reliability measures observable controls, not model intelligence.
- Public reports are sanitized and may expose only anonymized/aggregate data.

## Output contract
The package preserves the existing eleven JSON artifacts for compatibility. The Reliability Envelope is embedded into `01_baseline.json`, `09_final_benchmark.json`, `10_public_benchmark.json`, and the two Markdown reports.

## Validation
```bash
python scripts/run_audit.py check
python scripts/run_audit.py validate ./audit-output
python scripts/run_audit.py inventory ./my-system --output ./system-inventory.json
```

Python 3.10+; deterministic scripts require only the standard library and do not require network access.


## Dependency classification
Targets may declare runtime-generated, external, informational, optional references, and intentional reference-only edges in `config/dependency-contract.json`. Declared non-packaged references are not treated as missing packaged dependencies. This keeps dependency integrity strict without penalizing legitimate runtime artifacts or external tools.


## Context routing contract
Targets may define `config/context-routing.json` with `always_active`, `on_demand`, `historical`, and `excluded` path patterns. Context Efficiency is evaluated on the material that can actually compete for active model attention rather than on the entire stored knowledge estate. Unclassified prompt-like surfaces remain active by default.

See [offline metrics and benchmark](references/evaluation.md). Static release decisions are conditional or blocked. Regenerate old reports before validation. Custom public labels are ignored.
