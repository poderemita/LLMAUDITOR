# Scoring and gates

The auditor emits **dimension scores plus gate status**. Scores are diagnostic; gates are authoritative.

Reliability profile dimensions:
- Project Intent Maturity
- Context Efficiency
- Authority Quality
- Structural Reliability
- SEML
- MSH
- Testability
- Delivery Integrity

A weighted diagnostic composite is included for trend comparison, but it is explicitly **non-compensatory**: a BLOCKING dimension cannot be averaged away by high scores elsewhere.

The legacy SEML/MSH release gate remains for backward compatibility. The Reliability Profile adds `execution_readiness`, `release_readiness`, and `overall_status`.

Raw source count never directly increases Authority Quality. PIM evaluates externalized project definition, never the personal capability of the user.
