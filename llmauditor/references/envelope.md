## Reliability Preflight
### Project Intent Maturity (PIM)
Evaluate objective, audience/context, deliverable, constraints, inputs/evidence, non-goals, decision criteria, acceptance/validation, failure cases, and delivery contract.

PIM levels: PIM-0 through PIM-5. Missing objective or deliverable is BLOCKING in the static contract. If maturity is insufficient, produce Discovery Mode questions that can turn an idea into an execution-ready brief.

### Context Efficiency
Measure decision-relevant signal versus redundancy/ambiguity. Review significant-line redundancy, duplicate directives, large prompt surfaces, missing dependencies, stale/conflicting material, and phase routing. Semantic review may classify context as REQUIRED, SUPPORTING, HISTORICAL, REDUNDANT, STALE, CONFLICTING, or IRRELEVANT.

### Authority Quality
Separate source volume from source quality. Report `raw_source_count`, but score governance controls instead: provenance/source registry, precedence, freshness, contradiction resolution, decision traceability, and source classification. Semantic review must verify whether sources are actually authoritative for their claims.

### Structural Reliability
Determine whether critical expectations have become observable structures: state model, transitions, validators, schemas, regressions, dependency integrity, release/delivery gates, manifests/checksums.

## Phase 1 — SEML
Read [SEML](../frameworks/SEML.md) when examining temporal reliability.
SEML governs temporal evolution:
`Automation -> Execution -> Validation -> Correction -> Revalidation -> Learning -> Memory -> Improvement -> Delivery`.
Audit applicable stage coverage, loop closure, correction/revalidation discipline, and delivery gating. Learning and memory are target capabilities to inspect only if implemented or required by its brief; this skill owns no persistent learning store. A host-managed or intentionally absent memory layer is not a missing dependency. Stage-word presence cannot establish transition correctness.

## Phase 2 — MSH
Read [MSH](../frameworks/MSH.md) when examining operational variance.
MSH governs operational variance across: Prompt Engineering, Authority, Phase Consolidation, Factor Optimization, Variation Control, Regression, Dependency Orchestration, and Continuous Delivery.
Use prompt linting, authority analysis, factor analysis, variation contracts, dependency DAG analysis, fingerprints/state projections when present, and regression readiness.

## Reliability Postflight
### Testability
Prefer `Rule -> Invariant -> Test -> Expected Failure -> Expected Recovery`. Verify validators, automated tests, regression cases, schemas, expected-failure language, recovery/revalidation, and acceptance criteria.

### Delivery Integrity
A file existing is not sufficient proof of a valid delivery. Verify delivery contract, manifest/checksum/fingerprint lineage, delivery validation, version/status, dependency cleanliness, invalidation/staleness policy, and complete/atomic packaging when applicable. For files, archives, or media, apply [delivery checks](delivery.md).

## Multi-turn fulfillment and closure

When the audited system handles user tasks across turns, evaluate whether it preserves the active authorized objective, approvals, constraints and outstanding deliverables until the user completes, cancels or changes them. The latest message may steer an active task; it is not evidence that earlier unmet requirements were dropped. Record a requirement-to-evidence checklist in Reliability Preflight for multi-artifact tasks: each requested output, exact destination/format, acceptance condition, dependency and final verification evidence.

A missing requested artifact is a fulfillment defect even when every produced artifact passes its own format checks. Treat attempted generation, a file with the right name, or a successful process exit as insufficient evidence. Verify the exact final file exists, opens as the claimed format, contains the expected current content, matches its manifest/checksum, and is present in the requested delivery location. Reconcile explicit user requests with platform-specific delivery rules; do not silently suppress a requested local companion artifact because the platform does not accept it. Track local file readiness separately from platform upload or publication.

If a required operation fails, preserve the existing valid artifact, try an appropriate authorized fallback, and report a concrete blocker only after feasible paths are exhausted. Record failed attempts and unavailable checks as NOT VERIFIED/BLOCKED, never PASS. Closure requires every authorized checklist item to have post-change evidence or an explicit unresolved status presented to the user; never imply completion while required work remains.
