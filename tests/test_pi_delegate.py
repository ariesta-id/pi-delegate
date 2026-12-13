from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pi_delegate  # noqa: E402


class TestBuildPiArgs(unittest.TestCase):
    def test_scout_defaults(self) -> None:
        args = pi_delegate.parse_args(["scout", "--prompt", "map entry points"])
        pi_args = pi_delegate.build_pi_args(args)
        self.assertEqual(pi_args[0], "-p")
        self.assertIn("--no-session", pi_args)
        self.assertIn("--tools", pi_args)
        tools_idx = pi_args.index("--tools")
        self.assertEqual(pi_args[tools_idx + 1], "read,grep,find,ls")
        self.assertIn("--append-system-prompt", pi_args)
        self.assertEqual(pi_args[-2:], ["--", "map entry points"])

    def test_scout_extra_tools(self) -> None:
        args = pi_delegate.parse_args(
            ["scout", "--extra-tools", "codemode", "--prompt", "scan"]
        )
        pi_args = pi_delegate.build_pi_args(args)
        tools_idx = pi_args.index("--tools")
        self.assertEqual(pi_args[tools_idx + 1], "read,grep,find,ls,codemode")

    def test_build_with_session_and_extra_tools(self) -> None:
        args = pi_delegate.parse_args(
            [
                "build",
                "--session-id",
                "task-1",
                "--extra-tools",
                "codemode",
                "--model",
                "gpt-5",
                "--thinking",
                "high",
                "--prompt",
                "implement feature",
            ]
        )
        pi_args = pi_delegate.build_pi_args(args)
        self.assertIn("--session-id", pi_args)
        self.assertNotIn("--no-session", pi_args)
        self.assertIn("--model", pi_args)
        self.assertIn("--thinking", pi_args)
        tools_idx = pi_args.index("--tools")
        self.assertEqual(pi_args[tools_idx + 1], "+codemode")

    def test_review_no_tools(self) -> None:
        args = pi_delegate.parse_args(["review", "--prompt", "check diff"])
        pi_args = pi_delegate.build_pi_args(args)
        self.assertIn("--no-tools", pi_args)

    def test_ask_attach_and_extra_args(self) -> None:
        with mock.patch.dict(
            os.environ, {"PI_DELEGATE_EXTRA_ARGS": "--no-mcp --offline"}, clear=False
        ):
            args = pi_delegate.parse_args(
                [
                    "ask",
                    "--no-tools",
                    "--attach",
                    "src/app.py",
                    "--extra-arg=--verbose",
                    "--json",
                    "--prompt",
                    "explain",
                ]
            )
            pi_args = pi_delegate.build_pi_args(args)
        self.assertIn("--mode", pi_args)
        self.assertIn("--no-mcp", pi_args)
        self.assertIn("--offline", pi_args)
        self.assertIn("--verbose", pi_args)
        self.assertEqual(pi_args[-3:], ["--", "@src/app.py", "explain"])


class TestCollectStdinAndMain(unittest.TestCase):
    def test_collect_stdin_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            log_file = tmp_path / "build.log"
            spec_file = tmp_path / "spec.md"
            log_file.write_text("ERROR: boom", encoding="utf-8")
            spec_file.write_text("Fix the error.", encoding="utf-8")

            args = pi_delegate.parse_args(
                [
                    "review",
                    "--stdin-file",
                    str(log_file),
                    "--prompt-file",
                    str(spec_file),
                ]
            )
            payload = pi_delegate.collect_stdin(args, tmp_path)
            self.assertEqual(payload, "ERROR: boom\n\nFix the error.")

    def test_missing_pi_returns_127(self) -> None:
        with mock.patch("shutil.which", return_value=None):
            rc = pi_delegate.main(
                ["ask", "--pi-bin", "nonexistent-pi-binary", "--prompt", "hi"]
            )
        self.assertEqual(rc, 127)

    def test_main_invokes_subprocess_with_cwd_and_stdin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_completed = subprocess.CompletedProcess(args=["pi"], returncode=0)
            with (
                mock.patch("shutil.which", return_value="/usr/local/bin/pi"),
                mock.patch("subprocess.run", return_value=fake_completed) as run_mock,
            ):
                rc = pi_delegate.main(
                    ["scout", "--cwd", tmp, "--prompt", "list modules"]
                )
            self.assertEqual(rc, 0)
            run_mock.assert_called_once()
            _, kwargs = run_mock.call_args
            self.assertEqual(Path(kwargs["cwd"]).resolve(), Path(tmp).resolve())
            self.assertEqual(kwargs["input"], "")
            self.assertEqual(kwargs["timeout"], 300)


if __name__ == "__main__":
    unittest.main()
