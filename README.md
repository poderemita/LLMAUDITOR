<p align="center">
  <img src="llmauditor/assets/logo.svg" alt="LLMAUDITOR" width="600">
</p>

**LLMAUDITOR** is an AI skill and a local Python tool for reviewing the reliability of AI skills, plugins, agents, and workflows. It helps teams find conflicting instructions, missing dependencies, unsupported claims, and gaps in how they check their work.

## Why it matters

An article can cite a real study and still misrepresent its findings. LLMAUDITOR helps you inspect the workflow behind the article. Does it match each claim to a source? What happens when evidence is missing? Does anyone check the revised draft before publication?

## Who can use it?

| Audience | Example review |
| --- | --- |
| Writers, editors, and publishers | Check how an article workflow handles quotes, corrections, and final approval. |
| SEO specialists and content strategists | Find repetitive instructions across content briefs and flag unsupported ranking claims. |
| Researchers and analysts | Trace conclusions to primary sources and distinguish evidence from inference. |
| Developers and AI teams | Inspect tool permissions, dependencies, and tests for regressions. |
| Product and operations teams | Compare task success, latency, and cost per accepted result using labeled trial data. |

## Try it as a skill

Copy the [llmauditor](llmauditor/) folder into your client's skills directory. For Codex, use `~/.agents/skills/llmauditor/`. Then try this prompt.

> $llmauditor Audit our SEO article workflow. Trace three factual claims to their sources, flag missing evidence, and suggest improvements without editing any files.

Reports use US English by default. Explicit language requests apply to the narrative. Source quotes and machine-readable identifiers stay intact.

## Run a local audit

The command-line tool uses Python 3.10 or later and the standard library. From the repository root, run this example against the included sample.

```bash
python llmauditor/scripts/run_audit.py audit llmauditor/examples/synthetic-system --mode audit-only --output audit-output
python llmauditor/scripts/run_audit.py validate audit-output
```

Open `audit-output/PRIVATE_REPORT.md` to review the findings. Validation checks report consistency. A valid report can still describe a blocked project. Keep private reports out of version control.

LLMAUDITOR includes [review guidance](llmauditor/references/platforms.md) for OpenAI Codex, Google Gemini CLI, Anthropic Claude Code, and OpenCode. Static checks flag issues for review. Verifying sources, measuring token savings, and assessing live model behavior require additional evidence.

[Skill instructions](llmauditor/SKILL.md) · [CLI guide](llmauditor/README.md) · [Evaluation methods](llmauditor/references/evaluation.md) · [Security](llmauditor/SECURITY.md)

## Technical reference

| Component | Details |
| --- | --- |
| Skill version | 3.0.1 |
| Codex entry point | [Instructions](llmauditor/SKILL.md) |
| Supporting material | [Task guides](llmauditor/references/) |
| Runtime and integrations | The Python 3.10+ CLI uses the standard library. Static audits require no model API or paid plugin. |

**Installation check.** Open a new Codex session and invoke `$llmauditor`. The installed folder should contain `SKILL.md` directly. Keep its supporting directories together and store project files separately.

**Verification.** Validate a synthetic report, then inspect the evidence for each high-severity finding. A rule match alone cannot establish an unsafe action.

## Updates and support

Review the [change history](https://github.com/poderemita/LLMAUDITOR/commits/main/) for fixes and enhancements. Record the commit ID when reproducing a result. To update, replace the complete skill folder from a single revision and repeat the verification step.

For help, [open an issue](https://github.com/poderemita/LLMAUDITOR/issues) with the version, operating system, steps to reproduce, and expected and actual results. Remove credentials and private project data.
