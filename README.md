# pi-delegate

A system-agnostic, agent-agnostic [Agent Skill](https://agentskills.io) for delegating context-heavy codebase exploration, log/diff triage, and scoped multi-file edits from any orchestrator coding agent to the local [`pi`](https://github.com/badlogic/pi-mono) coding agent CLI.

> **Note:** This skill was totally vibecoded with **Gemini 4 Neon (Medium)** via **Antigravity**.

## Why?

When working with a primary coding agent (Claude Code, Codex, Gemini CLI, Cursor, Antigravity, OpenCode, etc.), reading dozens of files, digesting huge CI logs, or running iterative edit-test-fix loops quickly bloats the main context window and burns token quota.

`pi-delegate` lets your primary agent stay lean as an **orchestrator** while offloading heavy lifting to `pi` through four clean profiles:

- **`scout`** — Read-only codebase exploration (`read,grep,find,ls`) returning concise `file:line` briefs.
- **`build`** — Scoped implementation and edit-test loops with optional `--session-id` follow-ups.
- **`review`** — Fast `--no-tools` triage of `git diff`, staged diffs, or large build/test logs.
- **`ask`** — Direct passthrough to `pi` with custom `--tools`, `--no-tools`, `--attach`, or `--json`.

## Prerequisites

- [`pi`](https://github.com/badlogic/pi-mono) installed and available on `PATH` (or configured via `PI_BIN` / `--pi-bin`).
- **Python 3.10+** (standard library only — zero third-party dependencies). Works with both `python3` and `uv run`.

## Installation

Clone this repository into your agent's skills directory:

```bash
# Generic / shared agents directory
git clone https://github.com/ariesta-id/pi-delegate ~/.agents/skills/pi-delegate

# Claude Code
git clone https://github.com/ariesta-id/pi-delegate ~/.claude/skills/pi-delegate

# Codex
git clone https://github.com/ariesta-id/pi-delegate ~/.codex/skills/pi-delegate

# Gemini CLI / Antigravity
git clone https://github.com/ariesta-id/pi-delegate ~/.gemini/skills/pi-delegate

# Project-local skill
git clone https://github.com/ariesta-id/pi-delegate .agents/skills/pi-delegate
```

## Quick Usage

```bash
# Read-only codebase scout
python3 scripts/pi_delegate.py scout \
  --cwd /path/to/repo \
  --prompt "Trace where authentication tokens are refreshed and list all call sites."

# Scoped build from a spec file with session reuse
python3 scripts/pi_delegate.py build \
  --cwd /path/to/repo \
  --session-id auth-fix \
  --prompt-file /tmp/spec.md

# Follow-up fix in the same session
python3 scripts/pi_delegate.py build \
  --cwd /path/to/repo \
  --session-id auth-fix \
  --prompt "Handle expired refresh tokens in test_auth.py as well."

# Review unstaged git diff without tools
python3 scripts/pi_delegate.py review \
  --cwd /path/to/repo \
  --diff \
  --prompt "List bugs, edge cases, and regressions with file:line references."

# Triage a build log
python3 scripts/pi_delegate.py review \
  --cwd /path/to/repo \
  --stdin-file build.log \
  --prompt "Identify the root cause and failing file:line."
```

## Configuration

| Variable / Flag | Purpose |
| :--- | :--- |
| `PI_BIN` / `--pi-bin` | Custom path or executable name for `pi` (defaults to `pi` on `PATH`). |
| `PI_DELEGATE_EXTRA_ARGS` / `--extra-arg` | Additional flags forwarded to `pi` (e.g. `--no-mcp`, `--offline`, or extension-specific flags). |
| `--model` / `--thinking` | Optional overrides; omitted by default so `pi` uses its own configured defaults. |
| `--timeout` | Subprocess timeout in seconds (default: `300`). |

## Running Tests

```bash
python3 -m unittest discover -s tests -v
# or
uv run -m unittest discover -s tests -v
```
