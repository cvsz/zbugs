"""Regression: validation failures report locations, never source contents."""

import contextlib
import io
import tempfile
import unittest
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


if __name__ == "__main__":
    unittest.main()
