"""Regression: validation failures report locations, never source contents."""

import contextlib
import io
import os
import subprocess
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

from scripts import validate_repo as vr

MARKER = "SYNTHETIC_MARKER_MUST_NOT_LEAK"


class ValidationLoggingTests(unittest.TestCase):
    def _assert_failure_without_source(self, relative_path, content):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            stderr = io.StringIO()
            with patch.object(vr, "ROOT", root), contextlib.redirect_stderr(stderr):
                result = vr.main()
            self.assertEqual(result, 1)
            output = stderr.getvalue()
            self.assertIn(relative_path, output)
            self.assertNotIn(MARKER, output)

    def test_broken_markdown_does_not_echo_query(self):
        self._assert_failure_without_source(
            "broken.md", f"[missing](missing.md?proof={MARKER})\n"
        )

    def test_python_error_does_not_echo_source_identifier(self):
        self._assert_failure_without_source(
            "scripts/broken.py",
            f"def broken():\n    {MARKER} = 1\n    global {MARKER}\n",
        )

    def test_bash_error_does_not_echo_source_line(self):
        self._assert_failure_without_source(
            "scripts/broken.sh", f"#!/usr/bin/env bash\necho {MARKER} >\n"
        )

    def test_yaml_error_does_not_echo_source_line(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML not installed")
        self._assert_failure_without_source(
            ".github/broken.yml", f"key: !{MARKER} value\n"
        )

    def test_python_compile_warning_does_not_echo_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "scripts" / "warning.py"
            path.parent.mkdir()
            path.write_text('x="\\q ' + MARKER + '"\n', encoding="utf-8")
            stderr = io.StringIO()
            with (
                patch.object(vr, "ROOT", root),
                contextlib.redirect_stderr(stderr),
                warnings.catch_warnings(),
            ):
                warnings.simplefilter("always")
                self.assertEqual(vr.validate_python_syntax(), [])
            self.assertNotIn(MARKER, stderr.getvalue())
            self.assertIn("warning.py:1: Python syntax warning", stderr.getvalue())

    def test_invalid_utf8_files_fail_without_traceback(self):
        for relative_path in ("broken.md", "scripts/broken.py", ".github/broken.yml"):
            with (
                self.subTest(path=relative_path),
                tempfile.TemporaryDirectory() as temp,
            ):
                if relative_path.endswith(".yml"):
                    try:
                        import yaml  # noqa: F401
                    except ImportError:
                        self.skipTest("PyYAML not installed")
                root = Path(temp)
                path = root / relative_path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"\xff")
                stderr = io.StringIO()
                with patch.object(vr, "ROOT", root), contextlib.redirect_stderr(stderr):
                    try:
                        result = vr.main()
                    except (UnicodeError, OSError) as exc:
                        self.fail(f"uncaught file-read exception: {type(exc).__name__}")
                self.assertEqual(result, 1)
                self.assertIn(
                    relative_path + ": cannot read UTF-8 file", stderr.getvalue()
                )

    def test_invalid_percent_encoded_path_is_redacted(self):
        self._assert_failure_without_source("broken.md", f"[invalid](a%00{MARKER})\n")

    @unittest.skipIf(os.name == "nt", "Windows disallows newline filenames")
    def test_diagnostic_filename_does_not_inject_newline(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "broken\n::warning::.md"
            path.write_text("[missing](missing.md)\n", encoding="utf-8")
            stderr = io.StringIO()
            with patch.object(vr, "ROOT", root), contextlib.redirect_stderr(stderr):
                self.assertEqual(vr.main(), 1)
            self.assertNotIn("\n::warning::", stderr.getvalue())
            self.assertIn(r"broken\x0a::warning::.md", stderr.getvalue())

    def test_tracked_secret_filename_is_not_logged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            path = root / (MARKER + ".key")
            path.write_text("synthetic fixture", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "--", path.name], check=True)
            stderr = io.StringIO()
            with (
                patch.object(vr, "ROOT", root),
                patch.object(vr, "REQUIRED_PATHS", ()),
                contextlib.redirect_stderr(stderr),
            ):
                self.assertTrue(vr.validate_no_tracked_secrets())
                self.assertEqual(vr.main(), 1)
            self.assertIn("tracked-file security validation failed", stderr.getvalue())
            self.assertNotIn(MARKER, stderr.getvalue())

    def test_secret_scan_diagnostic_is_not_logged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            path = root / (MARKER + ".py")
            path.write_text("api_key = 'synthetic-fixture-only'\n", encoding="utf-8")
            stderr = io.StringIO()
            with (
                patch.object(vr, "ROOT", root),
                patch.object(vr, "REQUIRED_PATHS", ()),
                contextlib.redirect_stderr(stderr),
            ):
                self.assertTrue(vr.validate_no_secret_content())
                self.assertEqual(vr.main(), 1)
            self.assertIn(
                "source-content security validation failed", stderr.getvalue()
            )
            self.assertNotIn(MARKER, stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
