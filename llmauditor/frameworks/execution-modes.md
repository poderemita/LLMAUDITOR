# Execution modes

Execution mode is a mandatory control plane. It determines whether the auditor may only diagnose, may prepare remediation work, or may authorize the host to apply and validate changes.

## Selection gate
No mode is inferred. Before analysis begins, require exactly one of:

- `audit-only`
- `audit-and-propose`
- `audit-and-remediate`

The same mode must be recorded in all machine-readable artifacts and reports.

## audit-only
Purpose: independent diagnosis of the current system.

Allowed:
- inventory, baseline, SEML, MSH, severity scoring, release gating, private/public reports;
- high-level corrective direction attached to findings.

Forbidden:
- target mutation;
- executable patch sequence;
- claiming validation of changes that were not made.

Remediation artifacts exist only to preserve the 11-artifact contract and are marked `SKIPPED_BY_MODE`.

## audit-and-propose
Purpose: diagnosis plus an implementation-ready remediation specification.

Allowed:
- everything in `audit-only`;
- prioritized remediation items;
- dependency order;
- validation criteria;
- host-generated patch/diff proposals where safe.

Forbidden:
- target mutation.

All plan items remain `NOT_EXECUTED`. Validation and regression remain `PENDING`.

## audit-and-remediate
Purpose: diagnosis, authorized correction, and proof that the correction did not degrade reliability.

Required sequence:
1. complete SEML audit;
2. complete MSH audit;
3. consolidate findings;
4. freeze the baseline fingerprint/snapshot;
5. create a dependency-aware remediation queue;
6. apply the smallest sufficient changes through the authorized host;
7. maintain a change ledger;
8. re-audit the corrected state;
9. validate SEML and MSH;
10. run regression comparison;
11. only mark fixes `VERIFIED` after evidence confirms resolution.

The deterministic Python scanner is read-only. It can validate a `--post-target`, but it does not edit the audited repository itself.

## Authorization does not expand implicitly
Choosing `audit-and-remediate` authorizes in-scope file mutation. It does not itself authorize arbitrary code execution, network access, installer execution, credential use, or external destructive operations.
