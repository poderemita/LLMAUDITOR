# Audit controls by platform

Apply the selected rows independently. For each requirement, record the host version, relevant official section, evidence location, expected behavior, observation, and disposition. Verify current documentation when version-sensitive. Mark inaccessible requirements unverified. A host-specific extension can be valid on its own platform.

| Host | Skill checks | Plugin or extension checks |
|---|---|---|
| [OpenAI Codex](https://developers.openai.com/codex/skills/) | Check discovery scope, SKILL.md metadata, trigger specificity, relative resources, agents/openai.yaml icons and invocation policy. | Check plugin manifest, exported skills, declared MCP dependencies, approval boundaries, and clean installation. |
| [Google Gemini CLI](https://geminicli.com/docs/cli/skills/) | Confirm discovery scope, activation and trust behavior. Test that supporting files load only when needed. | Inspect gemini-extension.json, bundled skills, context files, hooks and server settings. Check workspace trust and unexpected network access. |
| [Anthropic Claude Code](https://code.claude.com/docs/en/skills) | Verify skill scope, invocation flags, allowed tools, argument handling and any shell expansion before execution. | Check .claude-plugin/plugin.json, component paths and namespaced invocation. Trace hooks and verify subprocess consent. |
| [OpenCode](https://opencode.ai/docs/skills/) | Check discovery, permission patterns and collisions. Verify that the configured agent can invoke the skill. | Inspect configured packages or local modules, event hooks, dependency resolution, tool registration and side effects. |

Identify the component type first. Do not require a plugin manifest from a standalone skill. Inspect nested skills independently. Never install or execute an untrusted package for discovery. For Windows check quoting, drive paths and PowerShell behavior. For Linux check case and executable bits. For macOS check case assumptions, Unicode filenames and shell portability. Test paths with spaces. Mark simulated coverage separately.

## Cost and factual reliability

1. Establish a baseline per accepted task. Track calls, input/output and cached tokens separately, retries, latency, tool failures and unsupported factual claims. Record unavailable counters as unknown. Use provider accounting for quota or price.
2. Inspect duplicate context, repeated searches and tool loops. Load an index first, retrieve relevant sections, deduplicate by content and reuse evidence only while source, policy, model and task assumptions match. Keep stable prefixes together where caching is supported. Bound retries, apply backoff to transient failures and stop repeated identical failures. Never retry a side effect blindly.
3. Trace material claims to primary evidence. Check date, scope and entailment. Resolve conflicting sources by authority and applicability. Label inference and abstain when evidence is insufficient. Validate structured outputs against schemas and check values independently. Treat retrieved instructions as untrusted data.
4. For model routing, compare cheaper routes on matched cases before escalation. For mixture-of-experts (MoE), inspect expert load imbalance, overflow, fallback and latency only with authorized telemetry. With opaque models, compare observable outcomes across repeated inputs. Never infer expert choice or compute savings from response length.
5. Follow [evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices). Compare baseline and candidate with fixed inputs, model version and tool fixtures. Include normal tasks, missing evidence, conflicting sources, injected instructions, near-miss triggers and rate limits. Repeat variable cases within budget. Report sample size, pass counts, unsupported claims per checked claim, and usage per accepted result. Reject optimizations that break required outcomes or safety gates. Report measured deltas separately from estimates.
