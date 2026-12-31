"""Tests for qodo_push_gate.py. Run: python3 -m unittest discover -s tests -v"""
import hashlib
import json
import types
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parents[2] / "skills" / "qodo-pre-push-gate" / "scripts" / "qodo_push_gate.py"
sys.path.insert(0, str(SCRIPT.parent))
import qodo_push_gate as gate  # noqa: E402


def sh(args, cwd, **kw):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True, **kw).stdout.strip()


class Repo:
    """A work repo with an `origin` bare remote and one commit on main."""

    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="qpg-"))
        self.remote = self.tmp / "remote.git"
        self.work = self.tmp / "work"
        sh(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], self.tmp)
        sh(["git", "init", "-q", "-b", "main", str(self.work)], self.tmp)
        for k, v in (("user.email", "t@example.com"), ("user.name", "T"), ("commit.gpgsign", "false"),
                     ("tag.gpgsign", "false")):
            sh(["git", "config", k, v], self.work)
        sh(["git", "remote", "add", "origin", str(self.remote)], self.work)
        self.commit("README.md", "hello\n", "init")
        sh(["git", "push", "-q", "-u", "origin", "main"], self.work)
        sh(["git", "checkout", "-q", "-b", "feature"], self.work)

    def commit(self, name, content, msg):
        (self.work / name).write_text(content)
        sh(["git", "add", "-A"], self.work)
        sh(["git", "commit", "-q", "-m", msg], self.work)
        return sh(["git", "rev-parse", "HEAD"], self.work)

    def snapshot_tree(self):
        idx = self.tmp / "snap.idx"
        env = dict(os.environ, GIT_INDEX_FILE=str(idx))
        for args in (["read-tree", "HEAD"], ["add", "-A"]):
            subprocess.run(["git", *args], cwd=self.work, env=env, check=True, capture_output=True)
        tree = subprocess.run(["git", "write-tree"], cwd=self.work, env=env, check=True,
                              capture_output=True, text=True).stdout.strip()
        idx.unlink()
        return tree

    def rev(self, r):
        return sh(["git", "rev-parse", r], self.work)

    def result(self, *, base=None, tree=None, complete=True, findings=()):
        findings = list(findings)
        return {
            "findings": findings,
            "finding_state": {"complete": complete, "introduced": [f["id"] for f in findings],
                              "still_open": [], "resolved": [], "dismissed": []},
            "review_agent_comment": None,
            "meta": {"coverage": {"complete": complete}, "analysis": {"mode": "full"},
                     "run": {"id": "run1", "effort": {"requested": "auto", "effective": "lite"},
                             "snapshot": {"base_sha": base or self.rev("origin/main"),
                                          "commit_sha": self.rev("HEAD"),
                                          "tree_sha": tree or self.rev("HEAD^{tree}")}}},
        }

    def run(self, args, stdin="", env=None):
        e = dict(os.environ)
        e.update(env or {})
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.work, input=stdin,
                              capture_output=True, text=True, env=e)

    def record(self, result, env=None):
        f = self.tmp / "result.json"
        f.write_text(json.dumps(result))
        return self.run(["record", "--result-file", str(f)], env=env)

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def claude_payload(cmd, cwd, tool="Bash"):
    return json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": cmd},
                       "cwd": str(cwd), "session_id": "s"})


def agy_payload(cmd, cwd, tool="run_command"):
    return json.dumps({"hookEventName": "PreToolUse", "cwd": str(cwd), "workspacePaths": [str(cwd)],
                       "toolCall": {"id": "t1", "name": tool, "args": {"CommandLine": cmd, "Cwd": str(cwd)}}})


class PushDetection(unittest.TestCase):
    CASES = {
        "git push": True,
        "git push origin HEAD 2>&1 | tail -5": True,
        "cd sub && git push -u origin feat": True,
        "git -C /x push": True,
        "bash -lc 'git push origin main'": True,
        "FOO=1 git push": True,
        "git status;git push": True,
        "git status\ngit push": True,
        "(git push)": True,
        "git log --oneline": False,
        "echo 'git push'": False,
        "git commit -m 'fix; git push later'": False,
        "git pushx": False,
        "if git push; then echo ok; fi": True,
        "while true; do git push && break; done": True,
        "git --git-dir=/x/.git push": True,
    }

    def test_detection(self):
        for cmd, expected in self.CASES.items():
            with self.subTest(cmd=cmd):
                self.assertEqual(bool(gate.find_pushes(cmd, "/w")), expected)

    def test_cwd_tracking(self):
        self.assertEqual(gate.find_pushes("cd sub && git push", "/w")[0]["cwd"], "/w/sub")
        self.assertEqual(gate.find_pushes("git -C /other push", "/w")[0]["cwd"], "/other")

    def test_redirection_fd_is_not_a_refspec(self):
        # Regression: `2>&1` used to leave "2" behind as a push source (found in a live Claude run).
        self.assertEqual(gate.find_pushes("git push origin e2e2/claude:e2e2/claude 2>&1 | tail -5", "/w")[0]["args"],
                         ["origin", "e2e2/claude:e2e2/claude"])
        self.assertEqual(gate.find_pushes("git push origin HEAD 2> err.txt", "/w")[0]["args"], ["origin", "HEAD"])

    def test_git_dir_and_work_tree_select_repo(self):
        self.assertEqual(gate.find_pushes("git --git-dir=/other/.git push", "/w")[0]["cwd"], "/other")
        self.assertEqual(gate.find_pushes("git --work-tree /wt push", "/w")[0]["cwd"], "/w")
        self.assertEqual(gate.find_pushes("git --git-dir=/srv/bare.git push", "/w")[0]["cwd"], "/srv/bare.git")

    def test_unparseable_mentioning_push_fails_closed(self):
        self.assertTrue(gate.find_pushes("git push 'unterminated", "/w")[0].get("unparsed"))

    def test_needs_gate(self):
        self.assertTrue(gate.push_needs_gate(["origin", "feature"]))
        self.assertFalse(gate.push_needs_gate(["--dry-run"]))
        self.assertFalse(gate.push_needs_gate(["origin", "--delete", "old"]))
        self.assertFalse(gate.push_needs_gate(["origin", ":old"]))


class GateBehaviour(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        self.r.commit("a.py", "print(1)\n", "change")

    def tearDown(self):
        self.r.close()

    def hook(self, agent, payload):
        return self.r.run(["hook", "--agent", agent], stdin=payload)

    def test_claude_denies_then_allows_after_record(self):
        p = self.hook("claude", claude_payload("git push -u origin feature 2>&1 | tail -5", self.r.work))
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn("qodo-review skill", out["permissionDecisionReason"])
        self.assertIn("record <operation-id>", out["permissionDecisionReason"])
        rec = self.r.record(self.r.result())
        self.assertEqual(rec.returncode, 0, rec.stdout + rec.stderr)
        p = self.hook("claude", claude_payload("git push -u origin feature 2>&1 | tail -5", self.r.work))
        self.assertEqual((p.returncode, p.stdout), (0, ""))

    def test_codex_uses_same_contract(self):
        p = self.hook("codex", claude_payload("git push", self.r.work))
        self.assertEqual(json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_non_push_and_non_shell_are_silent(self):
        self.assertEqual(self.hook("claude", claude_payload("git status", self.r.work)).stdout, "")
        self.assertEqual(self.hook("claude", claude_payload("x", self.r.work, tool="Read")).stdout, "")

    def test_antigravity_always_exits_zero_with_decision(self):
        p = self.hook("antigravity", agy_payload("git push", self.r.work))
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["decision"], "deny")
        self.assertEqual(json.loads(self.hook("antigravity", agy_payload("ls", self.r.work)).stdout)["decision"], "allow")
        self.assertEqual(json.loads(self.hook("antigravity", agy_payload("x", self.r.work, "read_file")).stdout)["decision"], "allow")
        self.r.record(self.r.result())
        self.assertEqual(json.loads(self.hook("antigravity", agy_payload("git push", self.r.work)).stdout)["decision"], "allow")

    def assert_decision(self, agent, proc, allowed):
        self.assertEqual(proc.returncode, 0, proc.stderr)
        if agent == "antigravity":
            self.assertEqual(json.loads(proc.stdout)["decision"], "allow" if allowed else "deny")
        elif allowed:
            self.assertEqual(proc.stdout, "")
        else:
            self.assertEqual(json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_unreadable_input_blocks_only_possible_pushes(self):
        # A host that changes its hook format must neither lose every command nor let pushes through unseen.
        common = ("{not json %s", '["%s"]', '{"renamed": {"command": "%s"}}')
        folder = ', "cwd": "/work/github/push-notifications"}'
        common += ('{"renamed": "%s"' + folder,)
        shell = ('{"tool_name": "Bash", "tool_input": "%s"}', '{"tool_name": null, "tool_input": {"command": "%s"}}', '{"tool_name": "Bash", "input": {"command": "%s"}}',
                 '{"tool_name": "Bash", "tool_input": {"cmd": "%s"}}')
        agy = ('{"toolCall": "%s"}', '{"toolCall": {"name": null, "args": {"CommandLine": "%s"}}}', '{"toolCall": {"name": "run_command", "args": {"Command": "%s"}}}')
        for agent in ("claude", "codex", "antigravity"):
            for shape in common + (agy if agent == "antigravity" else shell):
                for command, allowed in (("ls", True), ("npm test", True), ("git status", True), ("git push", False),
                                         ("git -C repo push origin main", False), ("git 'pu'sh", False)):
                    with self.subTest(agent=agent, shape=shape, command=command):
                        self.assert_decision(agent, self.hook(agent, shape % command), allowed)

    def test_damaged_bytes_block_only_possible_pushes(self):
        for command, allowed in (("ls", True), ("git push", False)):
            payload = claude_payload(command, self.r.work).encode().replace(b'"command"', b'"comm\xffand"')
            p = subprocess.run([sys.executable, str(SCRIPT), "hook", "--agent", "claude"], cwd=self.r.work,
                               input=payload, capture_output=True)
            p.stdout = p.stdout.decode()
            self.assert_decision("claude", p, allowed)

    def test_recognized_push_stays_blocked_on_unexpected_error(self):
        # The raw input never spells "push", so only the parsed command shows that this is one.
        self.r.record(self.r.result())
        for receipt in (self.r.work / ".git/qodo-push-gate/receipts").glob("*.json"):
            receipt.write_text("[]", encoding="utf-8")
        p = self.hook("claude", claude_payload("git push", self.r.work).replace("push", "\\u0070ush"))
        self.assert_decision("claude", p, False)
        self.assertIn("could not evaluate", p.stdout)

    def test_denial_says_small_edits_need_a_review_too(self):
        # Without this, Codex followed "trivial edits need no review" instructions and gave up on the push.
        self.assertIn("small or trivial edits", self.hook("codex", claude_payload("git push", self.r.work)).stdout)

    def test_push_outside_repo_denied(self):
        p = self.hook("claude", claude_payload("git push", self.r.tmp))
        self.assertEqual(json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_new_commit_after_review_blocks_again(self):
        self.r.record(self.r.result())
        self.r.commit("b.py", "print(2)\n", "unreviewed")
        self.assertEqual(self.r.run(["status"]).returncode, 1)

    def test_superset_review_with_unrelated_untracked_file_accepted_unless_strict(self):
        (self.r.work / "notes.txt").write_text("scratch\n")  # unrelated untracked file
        rec = self.r.record(self.r.result(tree=self.r.snapshot_tree()))
        self.assertEqual(rec.returncode, 0, rec.stderr)
        self.assertIn("uncommitted files", self.r.run(["status"]).stdout)
        (self.r.work / ".git" / "info" / "exclude").write_text(".qodo/\n")
        (self.r.work / ".qodo").mkdir()
        (self.r.work / ".qodo" / "push-gate.json").write_text(json.dumps({"require_exact_tree": True}))
        self.assertEqual(self.r.run(["status"]).returncode, 1)
        self.assertNotEqual(self.r.record(self.r.result(tree=self.r.snapshot_tree())).returncode, 0)

    def test_review_of_locally_reverted_pushed_file_rejected(self):
        (self.r.work / "a.py").write_text("print('reverted locally')\n")  # differs from the commit
        rec = self.r.record(self.r.result(tree=self.r.snapshot_tree()))
        self.assertNotEqual(rec.returncode, 0)
        self.assertIn("uncommitted version of a.py", rec.stderr)

    def test_superset_whose_worktree_changed_since_review_rejected(self):
        rec = self.r.record(self.r.result(tree="1" * 40))
        self.assertNotEqual(rec.returncode, 0)
        self.assertIn("no longer in the working tree", rec.stderr)

    def test_tightening_coverage_policy_invalidates_incomplete_receipt(self):
        (self.r.work / ".git" / "info" / "exclude").write_text(".qodo/\n")
        (self.r.work / ".qodo").mkdir()
        cfg = self.r.work / ".qodo" / "push-gate.json"
        cfg.write_text(json.dumps({"require_complete_coverage": False}))
        self.assertEqual(self.r.record(self.r.result(complete=False)).returncode, 0)
        cfg.write_text(json.dumps({"require_complete_coverage": True}))
        self.assertIn("complete coverage", self.r.run(["status"]).stdout)

    def test_bypass_attempts_denied(self):
        self.r.record(self.r.result())
        for cmd in ("git push --no-verify", "QODO_PUSH_GATE_SKIP=1 git push", "git -c core.hooksPath=/dev/null push"):
            with self.subTest(cmd=cmd):
                out = json.loads(self.hook("claude", claude_payload(cmd, self.r.work)).stdout)
                self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_export_skip_anywhere_denied(self):
        self.r.record(self.r.result())
        cmd = "git commit --allow-empty -m x; export QODO_PUSH_GATE_SKIP=1; git push"
        out = json.loads(self.hook("claude", claude_payload(cmd, self.r.work)).stdout)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_repo_option_and_url_resolve_to_remote(self):
        self.r.record(self.r.result())
        url = str(self.r.remote)
        for cmd in (f"git push --repo={url}", f"git push --repo {url}", f"git push {url} feature"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.hook("claude", claude_payload(cmd, self.r.work)).stdout, "")
        sh(["git", "init", "-q", "--bare", str(self.r.tmp / "other.git")], self.r.tmp)
        out = self.hook("claude", claude_payload(f"git push --repo={self.r.tmp / 'other.git'}", self.r.work)).stdout
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_tags_only_push_does_not_check_head(self):
        sh(["git", "tag", "old", "origin/main"], self.r.work)  # a commit the remote has
        self.assertEqual(self.hook("claude", claude_payload("git push --tags", self.r.work)).stdout, "")

    def deny(self, cmd):
        out = self.hook("claude", claude_payload(cmd, self.r.work)).stdout
        return json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"] if out else None

    def test_signed_flag_does_not_swallow_the_remote(self):
        root = str(self.r.work)
        remote, targets = gate.push_targets(root, ["--signed", "origin", "main"])
        self.assertEqual((remote, [l for l, _ in targets]), ("origin", ["main"]))

    def test_split_push_and_fetch_url_refused(self):
        sh(["git", "checkout", "-q", "main"], self.r.work)  # main is on the fetch server
        sh(["git", "init", "-q", "--bare", str(self.r.tmp / "push.git")], self.r.tmp)
        sh(["git", "remote", "set-url", "--push", "origin", str(self.r.tmp / "push.git")], self.r.work)
        self.assertIn("pushes to a different URL", self.deny("git push origin main"))

    def test_bare_push_follows_remote_push_config(self):
        sh(["git", "checkout", "-q", "main"], self.r.work)  # HEAD alone would be allowed
        self.assertIsNone(self.deny("git push"))
        sh(["git", "config", "remote.origin.push", "refs/heads/feature:refs/heads/feature"], self.r.work)
        self.assertIn("feature", self.deny("git push"))

    def test_bare_push_matching_mode_checks_existing_remote_branches(self):
        sh(["git", "push", "-q", "origin", "main:feature"], self.r.work)  # feature exists remotely, behind local
        sh(["git", "fetch", "-q", "origin"], self.r.work)
        sh(["git", "checkout", "-q", "main"], self.r.work)
        sh(["git", "config", "push.default", "matching"], self.r.work)
        self.assertIn("feature", self.deny("git push origin"))

    def test_mirror_includes_custom_refs(self):
        sh(["git", "update-ref", "refs/custom/x", "HEAD"], self.r.work)
        _, targets = gate.push_targets(str(self.r.work), ["--mirror", "origin"])
        self.assertIn("refs/custom/x", [l for l, _ in targets])

    def test_wildcard_refspec_expands(self):
        self.assertIn("refs/heads/feature", self.deny("git push origin 'refs/heads/*:refs/heads/*'"))
        self.r.record(self.r.result())
        self.assertIsNone(self.deny("git push origin 'refs/heads/*:refs/heads/*'"))

    def test_pushing_other_branch_is_checked(self):
        sh(["git", "checkout", "-q", "main"], self.r.work)  # main is already on origin
        out = self.hook("claude", claude_payload("git push origin feature", self.r.work)).stdout
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertEqual(self.hook("claude", claude_payload("git push origin main", self.r.work)).stdout, "")

    def test_new_branch_to_empty_second_remote_blocked(self):
        sh(["git", "checkout", "-q", "main"], self.r.work)
        sh(["git", "init", "-q", "--bare", str(self.r.tmp / "other.git")], self.r.tmp)
        sh(["git", "remote", "add", "other", str(self.r.tmp / "other.git")], self.r.work)
        out = self.hook("claude", claude_payload("git push other main", self.r.work)).stdout
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_record_rejects_other_commit_review(self):
        res = self.r.result(tree="2" * 40)
        res["meta"]["run"]["snapshot"]["commit_sha"] = self.r.rev("HEAD~1")
        rec = self.r.record(res)
        self.assertNotEqual(rec.returncode, 0)
        self.assertIn("Review the commit you are pushing", rec.stderr)

    def test_record_rejects_incomplete_coverage(self):
        rec = self.r.record(self.r.result(complete=False))
        self.assertNotEqual(rec.returncode, 0)
        self.assertIn("coverage is not complete", rec.stderr)

    def test_record_rejects_error_envelope(self):
        bad = self.r.result()
        bad["error"] = {"code": "x"}
        rec = self.r.record(bad)
        self.assertNotEqual(rec.returncode, 0)
        self.assertIn("not a completed Qodo review result", rec.stderr)

    def test_review_base_newer_than_remote_blocks(self):
        # Review based on a local-only commit leaves that commit unreviewed.
        local_only = self.r.rev("HEAD")
        self.r.commit("c.py", "print(3)\n", "second")
        self.r.record(self.r.result(base=local_only))
        st = self.r.run(["status"])
        self.assertEqual(st.returncode, 1)
        self.assertIn("which origin does not have", st.stdout)

    def test_already_pushed_head_is_allowed(self):
        sh(["git", "checkout", "-q", "main"], self.r.work)
        self.assertEqual(self.r.run(["status"]).returncode, 0)

    def test_block_on_action_levels(self):
        (self.r.work / ".qodo").mkdir()
        (self.r.work / ".qodo" / "push-gate.json").write_text(json.dumps({"block_on_action_levels": ["action_required"]}))
        sh(["git", "add", "-A"], self.r.work)
        sh(["git", "commit", "-q", "-m", "config"], self.r.work)
        finding = {"id": "f1", "title": "Bad", "action_level": "action_required", "category": "Correctness"}
        rec = self.r.record(self.r.result(findings=[finding]))
        self.assertEqual(rec.returncode, 3, rec.stdout + rec.stderr)
        st = self.r.run(["status"])
        self.assertIn("block pushing", st.stdout)
        info = dict(finding, id="f2", action_level="informational")
        self.assertEqual(self.r.record(self.r.result(findings=[info])).returncode, 0)

    def test_open_finding_without_details_blocks_when_policy_blocks(self):
        (self.r.work / ".qodo").mkdir()
        (self.r.work / ".qodo" / "push-gate.json").write_text(json.dumps({"block_on_action_levels": ["action_required"]}))
        sh(["git", "add", "-A"], self.r.work)
        sh(["git", "commit", "-q", "-m", "config"], self.r.work)
        res = self.r.result()
        res["finding_state"]["introduced"] = ["ghost"]  # reported open, no details in findings[]
        self.assertEqual(self.r.record(res).returncode, 3)

    def test_record_by_operation_id_uses_qodo_status(self):
        fake = self.r.tmp / "qodo"
        result = self.r.tmp / "status.json"
        result.write_text(json.dumps(self.r.result()))
        fake.write_text(f"#!/bin/sh\n[ \"$1 $2\" = 'review status' ] || exit 9\ncat '{result}'\nexit ${{FAKE_RC:-0}}\n")
        fake.chmod(0o755)
        running = self.r.run(["record", "op-1"], env={"QODO_BIN": str(fake), "FAKE_RC": "2"})
        self.assertIn("still running", running.stderr)
        ok = self.r.run(["record", "op-1"], env={"QODO_BIN": str(fake)})
        self.assertEqual(ok.returncode, 0, ok.stderr)
        receipt = json.loads(next((self.r.work / ".git" / "qodo-push-gate" / "receipts").glob("*.json")).read_text())
        self.assertEqual(receipt["operation_id"], "op-1")

    def test_record_accepts_mcp_result_artifact(self):
        # get-managed-agent-result returns the review as a JSON string inside an envelope
        inner = json.dumps({"result": self.r.result(), "status": "completed"})
        envelope = {"agent_id": "a2a:pre-pr-review", "output": inner, "terminal_state": "completed"}
        ok = self.r.record(envelope)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        failed = {"agent_id": "a2a:pre-pr-review", "output": json.dumps({"result": self.r.result(), "status": "failed"}),
                  "terminal_state": "failed"}
        self.assertNotEqual(self.r.record(failed).returncode, 0)
        no_status = {"agent_id": "a2a:pre-pr-review", "output": json.dumps({"result": self.r.result()})}
        self.assertIn("did not complete", self.r.record(no_status).stderr)

    def test_record_accepts_single_mcp_result_page(self):
        envelope = json.dumps({"agent_id": "a2a:pre-pr-review", "terminal_state": "completed",
                               "output": json.dumps({"result": self.r.result(), "status": "completed"})})
        page = {"operation_id": "op-1", "status": "completed", "terminal": True, "chunk": envelope,
                "encoding": "json-ascii", "offset_bytes": 0, "total_chunks": 1, "next_cursor": None,
                "total_bytes": len(envelope), "sha256": hashlib.sha256(envelope.encode()).hexdigest()}
        self.assertEqual(self.r.record(page).returncode, 0)
        partial = dict(page, total_chunks=2, next_cursor="c2")
        self.assertIn("concatenate", self.r.record(partial).stderr)
        corrupt = dict(page, sha256="0" * 64)
        self.assertIn("sha256", self.r.record(corrupt).stderr)
        no_digest = {k: v for k, v in page.items() if k != "sha256"}
        self.assertIn("sha256", self.r.record(no_digest).stderr)

    def test_record_fails_when_post_check_fails_for_other_reasons(self):
        f = self.r.tmp / "result.json"
        f.write_text(json.dumps(self.r.result()))
        old_cwd, old_eval = os.getcwd(), gate.evaluate
        def boom(*a, **k):
            raise gate.GateError("git exploded")
        try:
            os.chdir(self.r.work)
            gate.evaluate = boom
            with self.assertRaisesRegex(gate.GateError, "git exploded"):
                gate.cmd_record(types.SimpleNamespace(result_file=str(f), operation_id=None))
        finally:
            gate.evaluate = old_eval
            os.chdir(old_cwd)

    def test_record_and_status_survive_split_url_default_remote(self):
        sh(["git", "remote", "set-url", "--push", "origin", str(self.r.tmp / "elsewhere.git")], self.r.work)
        rec = self.r.record(self.r.result())
        self.assertEqual(rec.returncode, 0, rec.stderr)
        self.assertTrue(any((self.r.work / ".git" / "qodo-push-gate" / "receipts").glob("*.json")))
        self.assertIn("pushes to a different URL", rec.stdout)
        st = self.r.run(["status"])
        self.assertEqual(st.returncode, 1)
        self.assertIn("BLOCK", st.stdout)


class GitBackstop(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        self.r.commit("a.py", "print(1)\n", "change")

    def tearDown(self):
        self.r.close()

    def test_real_git_push_blocked_then_allowed(self):
        inst = self.r.run(["install", "--agent", "claude"])
        self.assertEqual(inst.returncode, 0, inst.stderr)
        blocked = subprocess.run(["git", "push", "-q", "origin", "feature"], cwd=self.r.work, capture_output=True, text=True)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("push blocked", blocked.stderr)
        self.r.record(self.r.result())
        ok = subprocess.run(["git", "push", "-q", "origin", "feature"], cwd=self.r.work, capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)

    def test_skip_env(self):
        self.r.run(["install", "--agent", "claude"])
        ok = subprocess.run(["git", "push", "-q", "origin", "feature"], cwd=self.r.work, capture_output=True, text=True,
                            env=dict(os.environ, QODO_PUSH_GATE_SKIP="1"))
        self.assertEqual(ok.returncode, 0, ok.stderr)


    def test_tag_on_local_only_commit_blocked(self):
        self.r.run(["install", "--agent", "claude"])
        sh(["git", "tag", "-a", "v1", "-m", "v1"], self.r.work)
        blocked = subprocess.run(["git", "push", "-q", "origin", "v1"], cwd=self.r.work, capture_output=True, text=True)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("refs/tags/v1", blocked.stderr)

    def test_new_branch_to_empty_second_remote_blocked(self):
        self.r.run(["install", "--agent", "claude"])
        sh(["git", "checkout", "-q", "main"], self.r.work)
        sh(["git", "init", "-q", "--bare", str(self.r.tmp / "other.git")], self.r.tmp)
        sh(["git", "remote", "add", "other", str(self.r.tmp / "other.git")], self.r.work)
        blocked = subprocess.run(["git", "push", "-q", "other", "main"], cwd=self.r.work, capture_output=True, text=True)
        self.assertNotEqual(blocked.returncode, 0)


class Installer(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        self.home = self.r.tmp / "home"
        self.home.mkdir()
        self.env = {"HOME": str(self.home), "CODEX_HOME": str(self.home / ".codex")}

    def tearDown(self):
        self.r.close()

    def test_claude_merge_preserves_existing_and_is_idempotent(self):
        settings = self.r.work / ".claude" / "settings.json"
        settings.parent.mkdir()
        existing = {"permissions": {"allow": ["Bash(ls)"]},
                    "hooks": {"PreToolUse": [{"matcher": "Write", "hooks": [{"type": "command", "command": "lint"}]}]}}
        settings.write_text(json.dumps(existing))
        for _ in range(2):
            self.assertEqual(self.r.run(["install", "--agent", "claude"], env=self.env).returncode, 0)
        data = json.loads(settings.read_text())
        self.assertEqual(data["permissions"], existing["permissions"])
        groups = data["hooks"]["PreToolUse"]
        self.assertEqual(len(groups), 2)
        self.assertIn("$CLAUDE_PROJECT_DIR/.qodo/push-gate/qodo_push_gate.py", groups[1]["hooks"][0]["command"])
        self.assertTrue((self.r.work / ".qodo" / "push-gate" / "qodo_push_gate.py").exists())
        self.assertTrue(settings.with_name("settings.json.bak-qodo-push-gate").exists())
        self.r.run(["uninstall", "--agent", "claude"], env=self.env)
        self.assertEqual(json.loads(settings.read_text())["hooks"]["PreToolUse"], existing["hooks"]["PreToolUse"])

    def test_foreign_git_hook_preserved(self):
        hook = self.r.work / ".git" / "hooks" / "pre-push"
        hook.write_text("#!/bin/sh\n# qodo-push-gate mentioned here\nexit 0\n")
        res = self.r.run(["install", "--agent", "claude"], env=self.env)
        self.assertEqual(res.returncode, 0)
        self.assertIn("left it unchanged", res.stderr)
        self.assertIn("exit 0", hook.read_text())

    def test_dry_run_writes_nothing(self):
        res = self.r.run(["install", "--agent", "claude", "--agent", "codex", "--dry-run"], env=self.env)
        self.assertEqual(res.returncode, 0, res.stderr)
        for rel in (".qodo", ".claude", ".codex", ".git/hooks/pre-push"):
            self.assertFalse((self.r.work / rel).exists(), rel)

    def installed_command(self, agent):
        path = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json", "antigravity": ".agents/hooks.json"}[agent]
        data = json.loads((self.r.work / path).read_text())
        groups = data["qodo-push-gate"]["PreToolUse"] if agent == "antigravity" else data["hooks"]["PreToolUse"]
        return groups[0]["hooks"][0]["command"]

    def run_installed(self, agent, shell_command, env=None):
        payload = (agy_payload if agent == "antigravity" else claude_payload)(shell_command, self.r.work)
        payload = payload[:-1] + ', "transcript_path": "/work/github/push-notifications/t.json"}'
        p = subprocess.run(["/bin/sh", "-c", self.installed_command(agent)], input=payload, capture_output=True, text=True,
                           cwd=self.r.work, env=dict(os.environ, CLAUDE_PROJECT_DIR=str(self.r.work), **(env or {})))
        self.assertEqual(p.returncode, 0, p.stderr)
        if not p.stdout.strip():
            return "silent"
        out = json.loads(p.stdout)  # exactly one JSON object, or the host ignores it
        return out["decision"] if agent == "antigravity" else out["hookSpecificOutput"]["permissionDecision"]

    def test_gate_that_cannot_run_blocks_only_possible_pushes(self):
        agents = ("claude", "codex", "antigravity")
        self.r.run(["install", *(a for agent in agents for a in ("--agent", agent))], env=self.env)
        self.r.commit("a.py", "print(1)\n", "unreviewed")
        script = self.r.work / ".qodo" / "push-gate" / "qodo_push_gate.py"
        broken_bin = self.r.tmp / "bin"
        broken_bin.mkdir()
        (broken_bin / "python3").write_text("#!/bin/sh\nexit 127\n")
        (broken_bin / "python3").chmod(0o755)
        no_python = {"PATH": f"{broken_bin}{os.pathsep}{os.environ['PATH']}"}

        def check(case, env=None):
            for agent in agents:
                passes = "allow" if agent == "antigravity" else "silent"
                for command, expected in (("ls", passes), ("git status", passes), ("echo 'a\\nb'", passes),
                                          ("git push", "deny"), ("git -C . push origin feature", "deny"),
                                          ("git 'pu'sh", "deny")):
                    with self.subTest(case=case, agent=agent, command=command):
                        self.assertEqual(self.run_installed(agent, command, env), expected)

        check("working")
        self.r.record(self.r.result())  # only a gate that really ran knows about the receipt
        for agent in agents:
            self.assertEqual(self.run_installed(agent, "git push"), "allow" if agent == "antigravity" else "silent")
        check("no python", no_python)
        script.write_text("print('partial output')\nraise SystemExit(1)\n")
        check("crash after output")
        shutil.rmtree(self.r.work / ".qodo")
        check("script missing")

    def test_antigravity_refuses_foreign_same_name_hook(self):
        f = self.r.work / ".agents" / "hooks.json"
        f.parent.mkdir()
        f.write_text(json.dumps({"qodo-push-gate": {"Stop": [{"command": "custom"}]}}))
        self.assertNotEqual(self.r.run(["install", "--agent", "antigravity"], env=self.env).returncode, 0)

    def test_uninstall_one_agent_keeps_shared_git_hook(self):
        self.r.run(["install", "--agent", "claude", "--agent", "codex"], env=self.env)
        hook = self.r.work / ".git" / "hooks" / "pre-push"
        self.r.run(["uninstall", "--agent", "claude"], env=self.env)
        self.assertTrue(hook.exists())
        self.assertTrue((self.r.work / ".qodo" / "push-gate" / "qodo_push_gate.py").exists())
        self.r.run(["uninstall", "--agent", "codex"], env=self.env)
        self.assertFalse(hook.exists())
        self.assertFalse((self.r.work / ".qodo" / "push-gate").exists())  # last agent gone: script removed

    def test_codex_and_antigravity_files(self):
        self.assertEqual(self.r.run(["install", "--agent", "codex", "--agent", "antigravity"], env=self.env).returncode, 0)
        codex = json.loads((self.r.work / ".codex" / "hooks.json").read_text())
        self.assertEqual(codex["hooks"]["PreToolUse"][0]["matcher"], "^Bash$")
        agy = json.loads((self.r.work / ".agents" / "hooks.json").read_text())
        handler = agy["qodo-push-gate"]["PreToolUse"][0]
        self.assertEqual(handler["matcher"], "run_command")
        self.assertIn(str(self.r.work / ".qodo" / "push-gate" / "qodo_push_gate.py"), handler["hooks"][0]["command"])

    def test_user_scope_paths(self):
        self.assertEqual(self.r.run(["install", "--agent", "claude", "--agent", "codex", "--agent", "antigravity",
                                     "--scope", "user"], env=self.env).returncode, 0)
        for rel in (".claude/settings.json", ".codex/hooks.json", ".gemini/config/hooks.json", ".qodo/push-gate/qodo_push_gate.py"):
            self.assertTrue((self.home / rel).exists(), rel)


if __name__ == "__main__":
    unittest.main()
