# LLM Reliability Engineering Framework — Reliability Envelope

The auditor treats reliability as an envelope around the two core methodologies.

## Reliability Preconditions
1. **Project Intent Maturity (PIM)** — has the project intent been externalized into objective, audience/context, deliverable, constraints, inputs/evidence, non-goals, decision criteria, acceptance criteria, failure cases, and delivery contract?
2. **Context Efficiency (CE)** — is active context high-signal, bounded, non-redundant, sufficiently explicit, and dependency-clean?
3. **Authority Quality (AQ)** — are sources governed by provenance, precedence, freshness, contradiction handling, traceability, and source classification? Raw source count never directly increases AQ.

## Core Methodologies
- **SEML** governs temporal evolution: execution → validation → correction → revalidation → learning → memory → improvement → delivery.
- **MSH** governs operational variance: authority, phase consolidation, factor routing, variation control, fingerprints, regression, dependencies, and continuous delivery.

## Reliability Outcomes
4. **Structural Reliability (SR)** — are critical expectations represented as states, validators, schemas, regressions, dependency rules, gates, and integrity surfaces?
5. **Testability** — can important rules be falsified by repeatable tests with expected failure/recovery behavior?
6. **Delivery Integrity** — can a delivered result be traced to a coherent run, dependency state, validation state, manifest/hash lineage, and release gate?

## Non-compensatory rule
A high average cannot compensate for a BLOCKING gate. The numeric diagnostic composite is descriptive; execution/release readiness is gate-driven.

## Canonical flow
`PROJECT INTENT → CONTEXT → AUTHORITY → STRUCTURAL BASELINE → SEML → MSH → TESTABILITY → DELIVERY INTEGRITY`
