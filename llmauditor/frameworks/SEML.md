# SEML — Sequential Event Memory Loop

SEML audits temporal reliability: whether a system can progress from intent to delivery while preserving correction, revalidation, learning, and memory.

Canonical loop:

`Automation → Execution → Validation → Correction → Revalidation → Learning → Memory → Improvement → Delivery`

## Audit questions
- Is every critical execution followed by a defined validation step?
- Can validation failure enter a correction path with named ownership?
- Is correction explicitly revalidated before release?
- If durable learning is in scope, does its implementation have validated provenance? If host-managed or absent by design, classify it NOT_APPLICABLE.
- Are memory reads/writes scoped, versioned, and reversible?
- Does improvement propagate back into future execution?
- Does delivery depend on a release gate rather than mere task completion?

## Common failure modes
Open loops, correction without revalidation, memory writes without provenance, stale memory reuse, one-shot validation, delivery before regression, and implicit transitions controlled only by natural-language inference.
