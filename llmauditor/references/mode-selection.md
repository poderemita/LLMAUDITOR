# Standard mode-selection gate

Before auditing an already-developed prompt, agent, skill, or LLM workflow, select the mode from the authorized scope. Ask only when scope is unclear.

When clarification is needed, present these options in US English unless another language is explicitly requested.

1. `audit-only` — analyze SEML + MSH; no executable remediation plan and no changes.
2. `audit-and-propose` — analyze SEML + MSH and prepare a remediation/patch plan; no changes.
3. `audit-and-remediate` — analyze SEML + MSH first, then apply authorized corrections and revalidate/regression-test the post-change state.

Accepted interactive aliases: `1`, `2`, `3`, provided the host normalizes them to the canonical names in all artifacts.

If the user changes mode during a run, treat that as a new authorization boundary. Never retroactively claim mutations were authorized before the explicit change.
