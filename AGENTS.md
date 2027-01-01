# AGENTS.md — Persistent project instructions

These instructions apply to all agent work in this repository, including
development, configuration, research, diagnostics, experiments, testing,
documentation, and read-only investigation. Follow the user's current request
and applicable higher-priority instructions. Preserve these rules when
bootstrapping or updating the project.

## 1. Before working

- Read this file, `docs/ai/HANDOFF.md` (if present), and relevant project docs.
- Review `docs/ai/INDEX.md` and open only the work logs relevant to the task.
  Do not load the entire history by default.
- Inspect the current working tree and, if Git is available, its status and
  revision. Distinguish pre-existing user changes from changes made this session.
- Identify the goal, constraints, affected components, and verification plan.
- Treat previous handoffs as context, not proof: verify assumptions against
  current code, configuration, and measured results.

## 2. Required documentation for every work session

Maintain the following Markdown files:

```text
docs/ai/
  HANDOFF.md                # Current state; optimized for new prompts
  INDEX.md                  # Chronological, searchable log index
  sessions/
    YYYY-MM-DD-HHMMSS-short-task.md
                            # Detailed, permanent record of one task/session
```

Create these directories and files if missing.

**Every substantive user request must receive a session log**, including
diagnostic-only work, unsuccessful attempts, and tasks that change no source
files. Start the log when beginning work and update it after important
milestones. Record the actual actions and outcomes, not intended work as
completed. Group repetitive commands or tiny edits where appropriate, but
retain enough detail to reproduce all meaningful changes and decisions.

At the end of the task, even if incomplete or blocked:

1. Finalize the session log.
2. Add or update its entry in INDEX.md.
3. Refresh HANDOFF.md to reflect the latest verified project state.
4. Include the paths of these documents in the user-facing completion message.

Keep one log per substantive task/session rather than one file per command.
If the task resumes, update the same log when practical. Never generate a new
log just because a log or handoff was updated. Do not recursively document
documentation changes.

If instructed not to modify files, or if filesystem access is read-only,
respect that constraint and provide the equivalent documentation in the
response; do not silently omit the record.

## 3. Required session log format

Use the following structure. Add sections when necessary.

```markdown
# [Specific task title]

- Date/time (include timezone):
- Status: in progress / completed / partial / blocked
- Starting revision (if available):
- User objective:
- Related logs:

## Summary
What was accomplished, why it matters, and the result in 3–6 bullets.

## Starting state
Relevant environment, versions, errors, assumptions, previous work, baseline
measurements, and pre-existing changes. State what was actually verified.

## Changes
| File / component | Change made | Why | Verification |
| --- | --- | --- | --- |
| relative/path | exact behavior/configuration changed | rationale | test/result |

Include added, modified, moved, and removed files and relevant functions,
classes, settings, or line ranges. For consequential adjustments, record the
before/after values. Do not paste entire source files; use precise references
or a short diff where necessary.

## Decisions and alternatives
Explain the technical rationale, evidence, tradeoffs, assumptions, and
important rejected approaches. Separate observed facts from hypotheses.

## Reproduction
- Required OS/runtime, dependencies, versions, and configuration.
- Working directory, input files and assets.
- Exact commands, arguments, seeds, and execution order.
- Expected output, output locations, and success criteria.
- Any prerequisites or manual steps needed to reproduce the result.

## Tests and observed results
| Check / command | Outcome | Evidence / output path |
| --- | --- | --- |
| command | PASS / FAIL / NOT RUN / BLOCKED | relevant evidence |

Include failures and attempted fixes, timings, warnings, and limitations.
Distinguish measured results from estimates. Do not invent results.

## Current limitations and risks
Record unresolved issues, unverified assumptions, regressions and blockers.

## Rollback / recovery
Explain how to safely revert consequential changes or recover the original
configuration, without overwriting unrelated user work.

## Next steps
Prioritized, concrete actions with prerequisites and success criteria.
```

## 4. Handoff optimized for future prompts

HANDOFF.md is the concise source of current project context. Rewrite it as
needed instead of appending a transcript. Keep it short, preferably under
100–150 lines, with links to detailed logs and primary evidence.

It should contain:

- Current research objective and key constraints.
- Current milestone and what is working, broken, incomplete, or untested.
- Current architecture and relevant entry points.
- Environment: confirmed OS, simulator versions, interpreter boundaries,
  dependencies, and how to launch the project.
- Latest important commands and results with paths to evidence.
- Established technical decisions and why they were made.
- Outstanding blockers, assumptions, and unresolved questions.
- The next 1–3 recommended tasks with acceptance criteria.
- Links to the latest session log and other relevant logs.

Update stale information rather than duplicating it. Do not turn handoff
documentation into a second README; link existing documentation instead.

INDEX.md should be a lightweight table with date, task, status, log link,
and a one-line outcome. Keep older logs intact. Add links among related
sessions when useful.

## 5. Research-specific reproducibility

For Isaac Sim, Isaac Lab, and bridge experiments, record when relevant:

- Actual simulator and driver versions, CPU/GPU/RAM, GPU/CPU physics backend,
  headless/rendering status, physics timestep, solver settings and contact
  configuration.
- Asset version/source, robot count, bridge geometry, mode shapes, structural
  parameters, pedestrian/controller parameters, seeds, warm-up and duration.
- Exact config path or immutable run configuration, experiment identifier,
  raw CSV/JSON/HDF5 output path, and analysis script/version.
- Real-time factor, physics steps/second, step latency, resource utilization,
  errors and failed trials. Do not equate GUI FPS with physics throughput.
- Validation, convergence checks, units, assumptions, uncertainty, and
  whether a result came from an analytical, reduced-order, or articulated
  simulation model.

Do not assume synchronization causes instability. Distinguish physical
observations, deliberate controller behavior, synthetic validation inputs,
and proposed hypotheses. Never report unrun simulations as results.

Keep large raw data and profiler captures in their designated results/log
directories, not in Markdown. Reference them from the session log.

## 6. Engineering and documentation discipline

- Preserve user work and original scenes/assets. Make minimal, reversible
  changes and ask before destructive or system-wide actions.
- Do not expose secrets, access tokens, credentials, unrelated personal
  information, or unnecessary machine-specific identifiers in logs. Redact
  sensitive command arguments and explain how to supply them safely.
- Use paths relative to the repository in documentation where possible.
- Record real commands and real outcomes. Mark skipped or unavailable
  checks explicitly. Never label unverified work as completed.
- Keep README.md, configs, and relevant usage documentation consistent with
  the implementation when commands or behavior change.
- Do not automatically commit, push, publish, or rewrite Git history unless
  the user requests it. If available, record the Git revision and relevant
  changed files; do not treat a commit as a substitute for a work log.
- Avoid indiscriminate transcripts or huge duplicated documentation. Prefer
  compact summaries, exact references, and evidence files.

## 7. Completion checklist

Before replying to the user, verify:

- [ ] The requested work has been completed or blockers are clearly stated.
- [ ] Relevant tests/benchmarks have run, or skipped checks are explained.
- [ ] Changed files, rationale, and reproducible steps are documented.
- [ ] The task's session log is finalized and indexed.
- [ ] HANDOFF.md reflects the current state and next steps.
- [ ] No secrets or unrelated user changes are recorded or overwritten.

When work begins from CODEX_SETUP.md or another task brief, preserve this
AGENTS.md rather than replacing it with a generic scaffold.
