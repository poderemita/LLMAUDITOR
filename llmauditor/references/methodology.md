# Methodology

The auditor combines deterministic static evidence with semantic review. Static collectors provide reproducible facts; semantic review decides whether those facts are materially relevant to the target domain.

## Reliability Envelope
Before SEML/MSH, audit Project Intent Maturity, Context Efficiency, Authority Quality, and the structural baseline. After SEML/MSH, audit Testability and Delivery Integrity.

The canonical system model is:
`PROJECT INTENT → CONTEXT → AUTHORITY → STRUCTURE → SEML → MSH → TESTABILITY → DELIVERY`.

## Quantity is not quality
- More sources do not imply higher Authority Quality.
- More context does not imply higher Context Efficiency.
- More files do not imply higher Structural Reliability.
- More tests do not imply meaningful Testability unless critical rules are covered.

## Baseline integrity
Reliability Preflight, SEML, and MSH must be analyzed against the same pre-remediation target. No mutation may occur between them.

## Discovery Mode
If PIM is insufficient, the auditor should identify unresolved fields and produce discovery questions. A host may use those questions to mature the project brief before production execution.

## Mode semantics
Execution modes remain `audit-only`, `audit-and-propose`, and `audit-and-remediate`. The Reliability Envelope does not broaden mutation authority.
