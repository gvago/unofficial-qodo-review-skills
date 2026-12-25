"""Run with python3 skills/qodo-recommend-reviewer/scripts/test_recommend.py."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("recommend.sh")
VALID = {"pull_requests": [{"metadata": {"author_login": "alice"}}]}


class RecommendTest(unittest.TestCase):
    def run_script(self, output, status=0):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, body in {
                "gh": 'case "$2" in view) echo author;; diff) echo file.py;; *) exit 99;; esac',
                "qodo": 'printf "%s\\n" "$RESPONSE"; exit "$STATUS"',
            }.items():
                command = root / name
                command.write_text("#!/bin/sh\n" + body + "\n")
                command.chmod(0o755)
            return subprocess.run(
                ["bash", str(SCRIPT), "owner/repo", "1", "--dry-run"],
                env=dict(os.environ, PATH=directory + os.pathsep + os.environ["PATH"],
                         RESPONSE=output, STATUS=str(status)),
                capture_output=True, text=True,
            )

    def test_expertise_flags_cannot_trigger_a_request(self):
        result = subprocess.run(
            ["bash", str(SCRIPT), "owner/repo", "1", "--outside-files"],
            env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("expertise.py", result.stderr)

    def test_valid_payload_with_surrounding_output(self):
        for indent in (None, 2):
            with self.subTest(indent=indent):
                result = self.run_script(
                    "QODO_NOTICE: update available\n" + json.dumps(VALID, indent=indent)
                    + "\ntrace abc123\n"
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("alice", result.stdout)

    def test_invalid_responses_fail(self):
        for output, status in [
            ('QODO_NOTICE\n{"pull_requests": [\ntrace abc123', 0),
            ('QODO_NOTICE\n{"unrelated": true}\ntrace abc123', 0),
            (json.dumps(VALID), 1),
            ('{"error":{"code":"invalid_token"}}', 0),
            ('{"code":"invalid_token","message":"rejected"}', 1),
            ('{"pull_requests":[],"qar_operation_result_truncated":true}', 0),
            ('{"pull_requests":[],"error":"failed"}', 0),
        ]:
            with self.subTest(output=output, status=status):
                self.assertNotEqual(self.run_script(output, status).returncode, 0)

    def test_no_history_is_a_noop(self):
        for payload, status in [({"pull_requests": []}, 0),
                                ({"error": {"code": "MT-NOT-FOUND"}}, 1)]:
            with self.subTest(payload=payload):
                result = self.run_script("notice\n" + json.dumps(payload) + "\ntrace abc", status)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("No Qodo PR history", result.stdout)


if __name__ == "__main__":
    unittest.main()
