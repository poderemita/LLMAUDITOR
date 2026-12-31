# Project layout and artifact recycling

Use this workflow for explicitly authorized cleanup of book and other file-based projects. Preserve the project's declared delivery contract and the relevant production skill. A folder named `temporary-builds`, `temporary`, or `cache` is not, by itself, permission or proof that its contents can be removed.

## Folder roles

For projects using a book project layout, keep the roles clear:

- `deliverables`: approved, user-facing products organized by language or publishing route, with only the files needed to use or submit the delivery, plus its README, manifest, and package when applicable.
- `technical`: durable sources, technical records, QA, configuration, templates, tools, and retained project history, except where the platform skill defines the canonical location for its project-specification master or semantic content source. Do not duplicate a source of truth just to make the tree look uniform.
- `temporary-builds`: reproducible candidate builds, intermediate exports, detailed QA output, caches, logs, and temporary working files. Keep any candidate or evidence still used by current review or validation.
- `previous-releases`: prior approved releases retained for recovery or traceability. Keep them separate from the active delivery and active candidate.

The applicable platform skill may define a per-title product tree and a ZIP beside the title folder. Preserve that canonical structure; use a root `deliverables`/`technical` split only when the project's organization calls for it. Do not move, rename, flatten, or duplicate files in a way that breaks paths, manifests, builders, or package contracts.

## Cleanup during development and release replacement

Distinguish ordinary workspace housekeeping from recycling an earlier approved release. During development, explicitly authorized cleanup may remove only verified regenerable temporary outputs or superseded candidates whose dependencies and evidence are no longer needed. Protect the current candidate, current semantic source, approved assets, reproducibility tools, and every baseline consumed by a still-open check. A previous approved release may be recycled only after its replacement is approved and reconciled.

Before any deletion, complete Reliability Preflight, SEML, and MSH against the same unchanged baseline. Inventory files and freeze hashes for active candidate and delivery artifacts; keep audit output outside the audited target. Establish authority from project state, approvals, manifests, and actual dependencies, never timestamps alone.

Classify each item as:

- **REQUIRED**: current semantic source, approved assets, build tools, or other live dependencies.
- **SUPPORTING**: candidate-bound evidence or a baseline consumed by an open or completed validation.
- **SUPERSEDED**: replaced delivery or rejected candidate, with replacement and dependency evidence established.
- **TEMPORARY**: disposable staging, cache, or generated output that can be recreated from preserved sources and tools.
- **UNVERIFIED**: unclear purpose, provenance, or dependency status; preserve it until resolved.

Only explicitly authorized `SUPERSEDED` and `TEMPORARY` items enter the deletion allowlist. Unclear items remain; continue independent cleanup where safe.

## Reconciliation and removal controls

Reconcile each standalone delivery with its archive before replacing or deleting it: exact entry sets, duplicate entries, CRC, byte counts, SHA-256, and standalone/archive equality. Bind archives to explicit path mappings when layouts differ. Confirm packaged semantic sources, approved descriptions, and artwork match the current technical sources. If a source changes, invalidate dependent evidence; never rewrite old QA hashes to manufacture a pass.

Trace build dependencies before removing technical trees. Preserve shared runtimes and fonts, or document and verify their replacement. Keep only baselines required by actual checks; retain useful older reports as compact, clearly historical evidence, not as active-candidate proof. Do not create a bulky archive of obsolete files when the user requested their removal.

Delete only exact, resolved paths inside the authorized project. Check containment and reject symlinks or reparse points that could escape the project boundary. Keep final deliveries and required dependencies protected. Record removed paths, counts, reclaimed bytes, and the baseline/allowlist used in a cleanup ledger in the project's technical records. A verification-only run must not erase that ledger.

## Release-version and JSON retention

For each title/language/product, retain no more than two officially approved releases: the current approved package and its immediate approved predecessor. Record those exact package versions and SHA-256 hashes in the title's `release-registry.json` under `release_history.current_approved` and `previous_approved`. Record zero or one active candidate separately under `active_candidate`; candidates never count as approved releases. Do not infer approval from a filename, version number, ZIP presence, or structural pass.

After the replacement is officially approved, candidate-bound checks pass, and the new delivery directory/ZIP reconcile, shift the former current release to previous and remove older releases using an exact allowlist. Keep prior release evidence only when an open check, legal/contractual rule, or explicit user decision requires it. Do not preserve redundant full trees or create a large archive when removal was requested.

Use `book.json` as the semantic source and `release-registry.json` as the project/release registry. Put technical choices in the master when its schema supports them. Keep a separate technical JSON only when a builder requires it; store one canonical copy and register its path base and SHA-256 in `technical_configurations`. Generated QA JSON and intermediate manifests belong with the active candidate in `temporary-builds`; retain only active evidence needed for open checks and a compact cleanup ledger after closure.

## Postflight

Recheck delivery bytes, missing approved targets, remaining sources and dependencies, manifests, and every affected artifact chain. Rebuild or refresh only derivatives invalidated by the cleanup or source changes. Mark remediation `VERIFIED` only for checks actually run. Keep platform preview, independent format certification, physical proof, and release authorization separate from package integrity. A later correction invalidates affected derivatives and must pass approval and revalidation before an earlier release is recycled.

Reusable cycle: `BASELINE → CLASSIFICATION → RECONCILIATION → EXACT_ALLOWLIST → DELETE → REVALIDATE → ACTIVE_CANDIDATE`.

## Stable identity and storage growth for every artifact type

Apply canonical-path updates to PDF, EPUB, DOCX, images, source assets and archives. Review each declared product's canonical_path and the registered ZIP filename before and after correction. New names with correction/status/date suffixes do not establish new products. Distinguish real reading/print, language, resolution, color, channel and panel differences before deduplication. SHA-256 matches identify byte duplicates; semantic inspection identifies different-byte revisions and legitimate variants. Neither authorizes deleting unique sources or an approved release.

Audit the producer as well as its visible outputs: unconditional copytree, timestamped backup creation, archive extraction during every package run, and alternate-filename recovery after a lock can create unchecked storage growth. A successful hash check alone does not close those defects. Regression must exercise repeated corrections and packaging, a blocked replacement, an unexpected output name, preserved distinct products, and bounded file-count/byte growth. Use `python scripts/run_audit.py inventory <target> --output <outside-target>` for a read-only all-format inventory and duplicate report when cleanup is requested; output must stay outside the audited root.

Record before/after counts and bytes by role, active checks and any retained-history reason. Retain only one active candidate per product and the permitted approved release lineage; do not duplicate each archive with an extracted history tree or move redundant builds elsewhere to hide them. Completed QA retains compact conclusions/hashes and only the detailed evidence still needed by an open review. Stage replacements under temporary names outside final delivery; on locks, stop and request document closure without changing canonical identity. Cleanup requires exact paths, hashes, containment/reparse checks, replacement evidence and dependency review. Final files, manifests, previews and archives must identify the same candidate.
