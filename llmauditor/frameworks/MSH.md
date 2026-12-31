# MSH — Modular Stochastic Hardening

MSH reduces operational variance in systems that contain stochastic model behavior. It does not attempt to make an LLM deterministic; it constrains the surfaces where nondeterminism can damage reliability.

Domains:
1. Prompt Engineering
2. Authority
3. Phase Consolidation
4. Factor Optimization
5. Variation Control
6. Regression
7. Dependency Orchestration
8. Continuous Delivery

## Core principle
Move critical decisions into explicit, inspectable contracts where practical; reserve open-ended model judgment for bounded tasks whose outputs are validated downstream.

## Common failure modes
Conflicting instructions, duplicated policy fragments, too many active prompt factors, free-form outputs where a schema is required, hidden dependencies, missing regression fixtures, and release processes that do not revalidate after prompt/model/configuration changes.
