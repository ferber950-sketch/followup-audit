import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from followup_audit.cli import main

DEMO = Path(__file__).resolve().parents[1] / "examples" / "demo.json"
AS_OF = ["--as-of", "2026-12-29T12:00:00Z"]


class CliTests(unittest.TestCase):
    def call(self, args, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.stdin", io.StringIO(stdin)), redirect_stdout(out), redirect_stderr(err):
            code = main(args)
        return code, out.getvalue(), err.getvalue()

    def test_json_demo(self):
        code, out, err = self.call([str(DEMO), *AS_OF, "--format", "json"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out)["summary"], {"open": 4, "overdue": 2, "pending": 2})

    def test_stdin(self):
        code, out, _ = self.call(["-", *AS_OF, "--format", "json"], '{"version": 1}')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["summary"]["open"], 0)

    def test_failure_gate(self):
        code, _, _ = self.call([str(DEMO), *AS_OF, "--fail-on-overdue"])
        self.assertEqual(code, 3)

    def test_gate_clear(self):
        code, _, _ = self.call(["-", *AS_OF, "--fail-on-overdue"], '{"version": 1}')
        self.assertEqual(code, 0)

    def test_bad_json(self):
        code, out, err = self.call(["-"], "{not json")
        self.assertEqual(code, 2)
        self.assertFalse(out)
        self.assertNotIn("not json", err)

    def test_duplicate_json_keys(self):
        code, _, err = self.call(["-"], '{"version":1,"version":1}')
        self.assertEqual(code, 2)
        self.assertIn("duplicate keys", err)

    def test_only_overdue(self):
        code, out, _ = self.call([str(DEMO), *AS_OF, "--only-overdue", "--format", "json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["summary"], {"open": 2, "overdue": 2, "pending": 0})
