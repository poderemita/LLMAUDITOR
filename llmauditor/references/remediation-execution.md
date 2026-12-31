# Remediation execution protocol

Use this protocol only in `audit-and-remediate`.

## Preconditions
- explicit `audit-and-remediate` selection;
- both SEML and MSH audits complete;
- baseline fingerprint captured;
- target scope known;
- remediation queue consolidated and dependency-ordered.

## Change discipline
Prefer minimal, local, reversible edits. Preserve intended behavior unless a finding specifically requires behavioral change. Do not broaden authority or weaken validation merely to increase a numeric score.

For each change, record privately:
- remediation item ID;
- affected file(s);
- original finding(s);
- intended effect;
- dependency/prerequisite;
- validation criterion;
- execution status.

## Status lifecycle
`PROPOSED → READY → APPLIED → VERIFIED`

A change may move to `VERIFIED` only after the corresponding finding disappears in the post-change audit and no higher-severity regression is introduced.

Use `FAILED_VALIDATION` if the change does not resolve the finding. Use `ROLLED_BACK` if the host restores the previous state after a regression.

## Regression rule
A score increase does not override a new P0/P1. Any newly introduced high-severity failure prevents a successful remediation conclusion.
