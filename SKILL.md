---
name: pi-delegate
description: >-
  Delegate context-heavy codebase exploration, log or diff triage, and
  well-scoped multi-file code changes to the local `pi` coding agent to keep the
  primary agent's context window and token budget lean. Use when asked to
  offload work to `pi`, use `pi` as a worker, save tokens/quota, or when a task
  involves reading many files, digesting large logs/diffs, or running iterative
  edit-and-test loops.
---

# Delegating Work to `pi`

Use your primary coding agent as the **orchestrator** (planning, architectural decisions, user alignment, final verification) and the local `pi` CLI as the **scout / builder / reviewer** via the bundled helper script [scripts/pi_delegate.py](./scripts/pi_delegate.py).

## When to Delegate vs. Keep Locally

| Delegate to `pi` | Keep in the Orchestrator |
| :--- | :--- |
| **Read-only scouting (`scout`):** tracing call paths, summarizing unfamiliar repos, finding all usages across many files — **do this BEFORE reading files yourself** | **Planning & decisions:** ambiguous requirements, architecture trade-offs, user alignment |
| **Substantial implementation (`build`):** new features, test suites, wide refactors, or tasks requiring multiple edit-test-fix loops | **Small or already-in-context edits:** if you already read the files and the change is straightforward (~1–5 files, < ~100 lines), edit directly — writing a spec + verifying costs more than editing |
| **Log / diff triage (`review`):** digesting long build/CI logs, stack traces, or first-pass `git diff` reviews | **Final verification:** inspecting `git status` and `git diff` after `pi` finishes editing |
| **Parallel independent subtasks:** fanning out multiple `pi_delegate.py` calls across modules | **Host-specific integrations:** tools, browsers, MCP servers, or UI capabilities only available to the primary agent |

## How to Run the Helper Script

Run [scripts/pi_delegate.py](./scripts/pi_delegate.py) with `python3` (Python 3.10+, zero external dependencies) or `uv run` from the skill directory (replace `<skill-dir>` with the directory containing this `SKILL.md`):

```bash
python3 <skill-dir>/scripts/pi_delegate.py <subcommand> [options]
# or
uv run <skill-dir>/scripts/pi_delegate.py <subcommand> [options]
```

The script automatically handles:
- Safe argument passing with zero shell-quoting bugs
- Clean stdin closing (prevents `pi -p` hangs waiting for EOF)
- Preserving `pi`'s configured default model and thinking level (only overrides when `--model` or `--thinking` is explicitly passed)
- Stateless runs (`--no-session`) by default, with opt-in named sessions via `--session-id`
- Optional custom `pi` binary path via `--pi-bin` or `PI_BIN`, and extra flags via `--extra-arg` or `PI_DELEGATE_EXTRA_ARGS`

### 1. Read-Only Scout (`scout`)

Enables read-only tools (`read,grep,find,ls` by default) so `pi` cannot edit files, and instructs `pi` to return a concise technical brief with exact `file:line` references.

```bash
python3 <skill-dir>/scripts/pi_delegate.py scout \
  --cwd <repo-path> \
  --prompt "<question>"
```

> Pass `--extra-tools <tool1,tool2>` (or `--tools <list>`) if your `pi` setup includes read-only extensions you want enabled during scouting.

### 2. Scoped Builder (`build`)

Uses `pi`'s default editing and shell tools. Pass `--session-id <id>` (alphanumeric start/end; `.`, `_`, `-` allowed) so you can send short follow-up fixes without re-sending the whole spec. For multi-line specs, write the spec to a temporary file and pass `--prompt-file`.

```bash
# Initial build task from a spec file
python3 <skill-dir>/scripts/pi_delegate.py build \
  --cwd <repo-path> \
  --session-id <task-id> \
  --prompt-file <spec.md>

# Follow-up in the same session if verification finds an issue
python3 <skill-dir>/scripts/pi_delegate.py build \
  --cwd <repo-path> \
  --session-id <task-id> \
  --prompt "<targeted feedback>"
```

> Pass `--extra-tools <tool>` to enable additional tools alongside `pi`'s defaults.

### 3. Diff / Log Triage (`review`)

Runs with `--no-tools` for fast, low-cost analysis of diffs or logs.

```bash
# Review unstaged git diff (use --diff-staged for staged changes)
python3 <skill-dir>/scripts/pi_delegate.py review \
  --cwd <repo-path> \
  --diff \
  --prompt "List bugs, edge cases, and regressions with file:line references."

# Triage a large log file
python3 <skill-dir>/scripts/pi_delegate.py review \
  --cwd <repo-path> \
  --stdin-file <build.log> \
  --prompt "Identify the root cause and failing file:line."
```

### 4. Direct Passthrough (`ask`)

For custom tool sets (`--tools ...` or `--no-tools`), `@file` attachments (`--attach <relpath>`), or JSONL event output (`--json`).

```bash
python3 <skill-dir>/scripts/pi_delegate.py ask \
  --cwd <repo-path> \
  --no-tools \
  --prompt "<question>"
```

## Orchestrator Checklist

- **Don't pre-read files `scout` already covered:** If `scout` gave you the symbols, line numbers, and import sites, go straight to writing the `build` spec instead of re-reading those files yourself first.
- **Keep specs concise and self-contained:** Bullet the goal, target files/dirs, constraints, verification command (`pytest`, `npm test`, `tsc`, etc.), and desired summary format. If the spec would be longer than the code change itself, edit directly instead of delegating.
- **Allow enough time for long runs:** The script defaults to `--timeout 300` (5 minutes); increase `--timeout` and your shell tool's timeout for large refactors or slow test suites.
- **Verify cheaply after `build`:** Run `git status --short` and `git diff --stat` (or `git diff` for small changes) in `<repo-path>` rather than re-reading every modified file in full. Only inspect specific lines if something in the diff looks suspicious.
