# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Cross-platform helper CLI for delegating tasks to the `pi` coding agent.

Provides safe argv passing (no shell quoting issues), clean stdin closing
(preventing `pi -p` hangs), native working-directory handling, and standard
delegation profiles (`scout`, `build`, `review`, `ask`).
"""

from __future__ import annotations

import argparse
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

SCOUT_DEFAULT_TOOLS = "read,grep,find,ls"

SCOUT_SYSTEM_PROMPT = (
    "Return only a concise, high-signal technical brief with exact file paths, "
    "line numbers, and key symbol names. Omit filler and narration."
)


def resolve_pi_bin(explicit_bin: str | None) -> str:
    """Resolve the `pi` executable from --pi-bin, PI_BIN, or PATH."""
    candidate = explicit_bin or os.environ.get("PI_BIN") or "pi"
    resolved = shutil.which(candidate)
    if resolved:
        return resolved
    # Allow an explicit path to an existing file even if not on PATH
    if Path(candidate).is_file():
        return str(Path(candidate).resolve())
    raise FileNotFoundError(
        f"Could not find `pi` executable ({candidate!r}). "
        "Ensure `pi` is installed and on PATH, or set PI_BIN / --pi-bin."
    )


def read_text_file(path: str) -> str:
    """Read a UTF-8 text file."""
    return Path(path).expanduser().read_text(encoding="utf-8", errors="replace")


def build_pi_args(args: argparse.Namespace) -> list[str]:
    """Build the CLI argument list passed to `pi`."""
    pi_args: list[str] = ["-p"]

    if args.mode_json:
        pi_args.extend(["--mode", "json"])

    if args.model:
        pi_args.extend(["--model", args.model])

    if args.thinking:
        pi_args.extend(["--thinking", args.thinking])

    if args.session_id:
        pi_args.extend(["--session-id", args.session_id])
    else:
        pi_args.append("--no-session")

    if args.offline:
        pi_args.append("--offline")

    if args.command == "scout":
        tools = args.tools or SCOUT_DEFAULT_TOOLS
        if args.extra_tools:
            tools = f"{tools},{args.extra_tools}"
        pi_args.extend(["--tools", tools])
        pi_args.extend(["--append-system-prompt", SCOUT_SYSTEM_PROMPT])
    elif args.command == "build":
        if args.tools:
            pi_args.extend(["--tools", args.tools])
        elif args.extra_tools:
            extras = ",".join(
                t if t.startswith(("+", "-")) else f"+{t}"
                for t in args.extra_tools.split(",")
                if t.strip()
            )
            if extras:
                pi_args.extend(["--tools", extras])
    elif args.command == "review":
        pi_args.append("--no-tools")
    elif args.command == "ask":
        if args.no_tools:
            pi_args.append("--no-tools")
        elif args.tools:
            pi_args.extend(["--tools", args.tools])

    if args.append_system_prompt:
        pi_args.extend(["--append-system-prompt", args.append_system_prompt])

    env_extra = os.environ.get("PI_DELEGATE_EXTRA_ARGS", "").strip()
    if env_extra:
        pi_args.extend(shlex.split(env_extra))

    for extra in args.extra_arg:
        pi_args.append(extra)

    if args.attach or args.prompt:
        pi_args.append("--")

    for att in args.attach:
        pi_args.append(f"@{att}")

    if args.prompt:
        pi_args.append(args.prompt)

    return pi_args


def collect_stdin(args: argparse.Namespace, cwd: Path) -> str:
    """Assemble stdin payload from optional git diff, stdin file, and prompt file."""
    parts: list[str] = []

    if args.command == "review" and (args.diff or args.diff_staged):
        git_cmd = ["git", "diff"]
        if args.diff_staged:
            git_cmd.append("--cached")
        diff_res = subprocess.run(
            git_cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if diff_res.returncode != 0:
            sys.stderr.write(
                f"git diff failed (exit {diff_res.returncode}): {diff_res.stderr}\n"
            )
            sys.exit(diff_res.returncode)
        if not diff_res.stdout.strip():
            sys.stderr.write("No git diff to review.\n")
            sys.exit(0)
        parts.append(diff_res.stdout)

    if args.stdin_file:
        parts.append(read_text_file(args.stdin_file))

    if args.prompt_file:
        parts.append(read_text_file(args.prompt_file))

    return "\n\n".join(parts)


def add_common_args(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--cwd",
        default=".",
        help="Working directory for `pi` (default: current directory).",
    )
    p.add_argument("--prompt", help="Prompt text (passed safely via argv).")
    p.add_argument(
        "--prompt-file",
        help="Path to a file containing the prompt or spec (piped to `pi` via stdin).",
    )
    p.add_argument(
        "--stdin-file",
        help="Optional file (e.g. build log) prepended to stdin before the prompt.",
    )
    p.add_argument(
        "--attach",
        action="append",
        default=[],
        help="Attach @file relative to --cwd (repeatable).",
    )
    p.add_argument(
        "--session-id",
        help="Reuse or create a named session (omitting uses --no-session).",
    )
    p.add_argument(
        "--append-system-prompt",
        help="Extra system prompt text or file path passed to `pi`.",
    )
    p.add_argument(
        "--model",
        help="Optional model override passed to `pi` (default: `pi`'s configured default).",
    )
    p.add_argument(
        "--thinking",
        help="Optional thinking level passed to `pi` (default: `pi`'s configured default).",
    )
    p.add_argument(
        "--offline",
        action="store_true",
        help="Pass --offline to `pi` to skip startup network checks.",
    )
    p.add_argument(
        "--json",
        dest="mode_json",
        action="store_true",
        help="Output JSONL events (--mode json).",
    )
    p.add_argument(
        "--pi-bin",
        help="Path or name of the `pi` executable (default: PI_BIN env var or `pi` on PATH).",
    )
    p.add_argument(
        "--extra-arg",
        action="append",
        default=[],
        help="Additional raw CLI flag/argument forwarded to `pi` (repeatable; use --extra-arg=--flag for dashed flags).",
    )
    p.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Timeout in seconds (default: 300).",
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="pi_delegate.py",
        description="Delegate tasks to the local `pi` coding agent with safe quoting and clean profiles.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_scout = sub.add_parser(
        "scout",
        help=f"Read-only codebase exploration (default tools: {SCOUT_DEFAULT_TOOLS}).",
    )
    add_common_args(p_scout)
    p_scout.add_argument("--tools", help="Override the default scout --tools list.")
    p_scout.add_argument(
        "--extra-tools",
        help="Comma-separated extra tools to append to the scout tool list.",
    )

    p_build = sub.add_parser(
        "build",
        help="Scoped code changes and edit-test loops (uses `pi`'s default tools).",
    )
    add_common_args(p_build)
    p_build.add_argument("--tools", help="Override `pi`'s default --tools list.")
    p_build.add_argument(
        "--extra-tools",
        help="Comma-separated extra tools to enable alongside defaults (prefixed with +).",
    )

    p_review = sub.add_parser(
        "review",
        help="No-tools review/triage of diffs, logs, or files.",
    )
    add_common_args(p_review)
    p_review.add_argument(
        "--diff",
        action="store_true",
        help="Pipe `git diff` from --cwd into `pi`.",
    )
    p_review.add_argument(
        "--diff-staged",
        action="store_true",
        help="Pipe `git diff --cached` from --cwd into `pi`.",
    )

    p_ask = sub.add_parser(
        "ask",
        help="Direct `pi` invocation with custom tool flags.",
    )
    add_common_args(p_ask)
    p_ask.add_argument("--tools", help="Custom --tools value passed to `pi`.")
    p_ask.add_argument(
        "--no-tools",
        action="store_true",
        help="Disable all tools (--no-tools).",
    )

    args = parser.parse_args(argv)
    if not args.prompt and not args.prompt_file:
        parser.error("Provide --prompt or --prompt-file.")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cwd = Path(args.cwd).expanduser().resolve()
    if not cwd.is_dir():
        sys.stderr.write(f"Working directory does not exist: {cwd}\n")
        return 2

    try:
        pi_bin = resolve_pi_bin(args.pi_bin)
    except FileNotFoundError as exc:
        sys.stderr.write(f"{exc}\n")
        return 127

    pi_args = build_pi_args(args)
    stdin_text = collect_stdin(args, cwd)
    cmd = [pi_bin, *pi_args]

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            input=stdin_text,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=args.timeout,
        )
        return proc.returncode
    except subprocess.TimeoutExpired:
        sys.stderr.write(f"pi_delegate timed out after {args.timeout}s.\n")
        return 124


if __name__ == "__main__":
    raise SystemExit(main())
