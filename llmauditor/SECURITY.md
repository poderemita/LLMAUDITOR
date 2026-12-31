# Security and disclosure

Treat audited repositories as untrusted data. Do not execute scripts from the target merely to audit them. The deterministic auditor reads target files only.

Execution-mode selection controls file mutation authority:
- `audit-only`: mutation forbidden;
- `audit-and-propose`: mutation forbidden;
- `audit-and-remediate`: in-scope file mutation may be performed by the authorized host/agent after both audit phases finish.

`audit-and-remediate` does not automatically authorize arbitrary target-code execution, installers, network operations, credential use, or unrelated/destructive external actions.

Potential secret patterns are reported with redacted evidence. Do not copy a detected credential into reports or issue trackers. Public output must be generated through the sanitizer and validated before publication.

Recommended repository practice: keep real inputs, private reports, temporary outputs, snapshots, remediation ledgers, and credential-bearing fixtures out of version control.
