#!/usr/bin/env python3
"""Qodo pre-push gate for coding agents.

Blocks an agent's `git push` until a completed Qodo local review covers the
commit being pushed, then lets the push through. One script serves three
coding-agent hook contracts (Claude Code, Codex, Antigravity) and an optional
git `pre-push` backstop.

Subcommands
  hook --agent {claude,codex,antigravity}   PreToolUse hook entry point (stdin JSON)
  record (<operation-id> | --result-file F) store a receipt for a completed review (CLI or MCP)
  status                                    show whether HEAD may be pushed
  git-pre-push <remote> <url>               git pre-push hook entry point
  install / uninstall                       wire or remove the hooks

This is a workflow guardrail, not a security boundary: an agent with shell
access can still edit its own hook configuration or receipts.
Python 3.8+, standard library only.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "1.3.1"
GATE_NAME = "qodo-push-gate"
RECEIPT_DIR = "qodo-push-gate"  # under `git rev-parse --git-common-dir`
CONFIG_FILE = Path(".qodo") / "push-gate.json"
ACTION_LEVELS = ("action_required", "remediation_recommended", "informational")
DEFAULT_CONFIG: Dict[str, Any] = {
    # Open findings at these levels block the push. Empty = only require a review.
    "block_on_action_levels": [],
    # Refuse receipts whose review reported incomplete coverage.
    "require_complete_coverage": True,
    # true: the reviewed tree must equal the pushed commit's tree exactly.
    # false: a review of HEAD's commit that also included uncommitted or untracked
    # files (a superset of what is pushed) is accepted and flagged in the receipt.
    "require_exact_tree": False,
}
GIT_GLOBAL_OPTS_WITH_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
SHELL_WRAPPERS = {"sh", "bash", "zsh", "dash", "ksh"}


# --------------------------------------------------------------------------- git helpers

class GateError(Exception):
    """A condition that must block a push (fail closed)."""


def git(args: List[str], cwd: str, check: bool = True) -> str:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise GateError(f"git {' '.join(args)} failed: {proc.stderr.strip() or proc.returncode}")
    return proc.stdout.strip() if proc.returncode == 0 else ""


def repo_root(cwd: str) -> str:
    root = git(["rev-parse", "--show-toplevel"], cwd, check=False)
    if not root:
        raise GateError(f"{cwd} is not inside a git repository")
    return root


def receipts_dir(root: str) -> Path:
    common = git(["rev-parse", "--git-common-dir"], root)
    path = Path(common)
    if not path.is_absolute():
        path = Path(root) / path
    return path / RECEIPT_DIR / "receipts"


def is_ancestor(root: str, ancestor: str, descendant: str) -> bool:
    proc = subprocess.run(["git", "merge-base", "--is-ancestor", ancestor, descendant], cwd=root, capture_output=True)
    return proc.returncode == 0


def resolve(root: str, rev: str) -> str:
    return git(["rev-parse", "--verify", "--quiet", rev + "^{commit}"], root, check=False)


def tree_of(root: str, rev: str) -> str:
    return git(["rev-parse", rev + "^{tree}"], root)


def default_remote(root: str) -> str:
    branch = git(["symbolic-ref", "--quiet", "--short", "HEAD"], root, check=False)
    remote = git(["config", f"branch.{branch}.remote"], root, check=False) if branch else ""
    return remote or "origin"


def load_config(root: str) -> Dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    path = Path(root) / CONFIG_FILE
    if path.is_file():
        try:
            user = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise GateError(f"cannot read {CONFIG_FILE}: {exc}")
        if not isinstance(user, dict):
            raise GateError(f"{CONFIG_FILE} must contain a JSON object")
        cfg.update({k: v for k, v in user.items() if k in DEFAULT_CONFIG})
    levels = cfg["block_on_action_levels"]
    if not isinstance(levels, list) or any(lvl not in ACTION_LEVELS for lvl in levels):
        raise GateError(f"block_on_action_levels must be a list drawn from {list(ACTION_LEVELS)}")
    return cfg


def is_zero(sha: Optional[str]) -> bool:
    return not sha or set(sha) == {"0"}


def not_on_remote(root: str, rev: str, remote: Optional[str], remote_sha: Optional[str] = None) -> List[str]:
    """Commits reachable from `rev` that the destination remote does not already have,
    judged by its remote-tracking refs as of the last fetch (and the destination tip git
    reports, if any). Missing refs make this stricter. A remote branch deleted or rewound
    since the last fetch is still trusted: a known, documented limitation."""
    args = ["rev-list", rev, "--not"]
    if remote:
        require_same_push_and_fetch_url(root, remote)
        args.append(f"--remotes={remote}")
    if not is_zero(remote_sha) and resolve(root, remote_sha):
        args.append(remote_sha)
    out = git(args, root)
    return out.split() if out else []


# --------------------------------------------------------------------------- receipts

def find_receipt(root: str, sha: str, cfg: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], str]:
    tree = tree_of(root, sha)
    path = receipts_dir(root) / f"{tree}.json"
    if not path.is_file() and not cfg["require_exact_tree"]:
        path = receipts_dir(root) / f"commit-{sha}.json"
    if not path.is_file():
        return None, f"no completed Qodo review is recorded for commit {sha[:12]} (tree {tree[:12]})"
    try:
        return json.loads(path.read_text(encoding="utf-8")), "ok"
    except (OSError, ValueError) as exc:
        return None, f"receipt {path} is unreadable: {exc}"


def blocking_findings(receipt: Dict[str, Any], cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    levels = set(cfg["block_on_action_levels"])
    # A finding whose level the result did not report counts as blocking whenever any level blocks.
    return [f for f in receipt.get("open_findings", [])
            if f.get("action_level") in levels or (levels and not f.get("action_level"))]


def evaluate(root: str, sha: str, remote: Optional[str] = "origin", remote_sha: Optional[str] = None) -> Tuple[bool, str]:
    """Decide whether commit `sha` may be pushed to `remote`. Returns (allowed, message).

    Allowed when the remote already has every commit, or when a recorded, complete
    review covers `sha` and its base is already on the remote, so that every commit
    being transferred lies inside the reviewed base..sha range."""
    cfg = load_config(root)
    if not not_on_remote(root, sha, remote, remote_sha):
        return True, f"{sha[:12]} is already on {remote or 'the remote'}; nothing new to review"
    receipt, why = find_receipt(root, sha, cfg)
    if receipt is None:
        return False, why
    base = (receipt.get("snapshot") or {}).get("base_sha") or ""
    if not base or not resolve(root, base) or not is_ancestor(root, base, sha):
        return False, f"recorded review base {base[:12] or '?'} is not an ancestor of {sha[:12]}"
    if not_on_remote(root, base, remote, remote_sha):
        return False, (
            f"the recorded review started at {base[:12]}, which {remote or 'the remote'} does not have, so some "
            "commits being pushed were not reviewed. Review from the merge base with the target branch "
            f"(run `git fetch {remote or 'origin'}` first if tracking refs are stale)")
    if cfg["require_complete_coverage"] and receipt.get("coverage_complete") is not True:
        return False, f"the recorded review of {sha[:12]} did not report complete coverage; review again"
    blockers = blocking_findings(receipt, cfg)
    if blockers:
        listed = "; ".join(f"[{f.get('action_level')}] {f.get('title')} ({f.get('id')})" for f in blockers[:5])
        return False, f"the Qodo review of {sha[:12]} has open findings that block pushing: {listed}"
    opens = receipt.get("open_findings", [])
    note = f"; {len(opens)} open finding(s) recorded, none at a blocking level" if opens else ""
    if receipt.get("reviewed_with_uncommitted_changes"):
        note += "; the review also included uncommitted files outside the pushed changes"
    return True, f"Qodo review {receipt.get('operation_id') or receipt.get('run_id')} covers {sha[:12]}{note}"


# --------------------------------------------------------------------------- qodo CLI

def qodo_executable() -> str:
    for candidate in (os.environ.get("QODO_BIN"), shutil.which("qodo"),
                      str(Path(os.environ.get("QODO_HOME", Path.home() / ".qodo")) / "bin" / "qodo")):
        if candidate and Path(candidate).exists():
            return candidate
    raise GateError("Qodo CLI not found (set QODO_BIN or install the Qodo Agentic Toolbox CLI)")


def fetch_result(operation_id: str) -> Dict[str, Any]:
    proc = subprocess.run([qodo_executable(), "review", "status", operation_id, "--json"],
                          capture_output=True, text=True)
    if proc.returncode == 2:
        raise GateError(f"review {operation_id} is still running; record it after it completes")
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        raise GateError(f"qodo review status exited {proc.returncode} without JSON: {proc.stderr.strip()[:300]}")
    if proc.returncode != 0:
        raise GateError(f"qodo review status failed: {json.dumps(data.get('error', data))[:300]}")
    return data


def working_snapshot_tree(root: str) -> str:
    """Tree of HEAD plus staged, unstaged and untracked (non-ignored) files, built in a
    temporary index so the user's index is untouched."""
    tmp_index = receipts_dir(root).parent / f"index.{os.getpid()}"
    tmp_index.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, GIT_INDEX_FILE=str(tmp_index))
    try:
        for args in (["read-tree", "HEAD"], ["add", "-A"]):
            subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, check=True)
        return subprocess.run(["git", "write-tree"], cwd=root, env=env, capture_output=True,
                              text=True, check=True).stdout.strip()
    except subprocess.CalledProcessError as exc:
        raise GateError(f"could not snapshot the working tree: {exc.stderr!r}")
    finally:
        tmp_index.unlink(missing_ok=True)


def verify_superset(root: str, reviewed_tree: str, base: str, head: str) -> None:
    """A review of HEAD that also included uncommitted files is accepted only when the
    reviewed snapshot holds the committed version of every path the push changes."""
    if working_snapshot_tree(root) != reviewed_tree:
        raise GateError(
            "the review included uncommitted changes that are no longer in the working tree, so the gate cannot "
            "confirm what it saw. Commit or stash, review again, then record")
    changed = git(["diff", "--name-only", "-z", base, head], root).split("\0")
    for path in filter(None, changed):
        committed = git(["rev-parse", "--verify", "--quiet", f"{head}:{path}"], root, check=False)
        reviewed = git(["rev-parse", "--verify", "--quiet", f"{reviewed_tree}:{path}"], root, check=False)
        if committed != reviewed:
            raise GateError(
                f"the review saw an uncommitted version of {path}, not the committed one being pushed. "
                "Commit or stash local edits to pushed files, review again, then record")


def unwrap_result(data: Any) -> Any:
    """Accept MCP results as well as `qodo review status --json`:
    - a single `get-managed-agent-result` page (`chunk` plus `sha256`, no further cursor), or
    - the assembled artifact: {"output": "{\"result\": {...}, \"status\": \"completed\"}", ...}."""
    if isinstance(data, dict) and isinstance(data.get("chunk"), str) and "findings" not in data:
        if data.get("next_cursor") is not None or data.get("total_chunks", 1) != 1:
            raise GateError("this MCP result has more than one chunk: concatenate every page's chunk in order, "
                            "check the sha256, save the joined text, then record --result-file")
        digest = data.get("sha256")
        if not digest or hashlib.sha256(data["chunk"].encode("utf-8")).hexdigest() != digest:
            raise GateError("MCP result chunk is missing its sha256 or does not match it; save the page as returned")
        try:
            data = json.loads(data["chunk"])
        except ValueError:
            raise GateError("MCP result chunk is not JSON")
    if isinstance(data, dict) and isinstance(data.get("output"), str) and "findings" not in data:
        state = data.get("terminal_state")
        try:
            inner = json.loads(data["output"])
        except ValueError:
            raise GateError("MCP result artifact has an unparseable output field")
        status = inner.get("status") if isinstance(inner, dict) else None
        if status != "completed" or state not in (None, "completed"):
            raise GateError(f"MCP review did not complete (terminal_state={state}, status={status})")
        data = inner.get("result")
    return data


def validate_result(data: Dict[str, Any], root: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    data = unwrap_result(data)
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list) or data.get("error"):
        raise GateError("not a completed Qodo review result (expected a findings list and no error)")
    run = (data.get("meta") or {}).get("run") or {}
    snap = run.get("snapshot") or {}
    tree, base, commit = snap.get("tree_sha"), snap.get("base_sha"), snap.get("commit_sha")
    if not tree or not base:
        raise GateError("review result has no meta.run.snapshot tree_sha/base_sha; upgrade the Qodo CLI")
    state_complete = (data.get("finding_state") or {}).get("complete")
    cov_complete = ((data.get("meta") or {}).get("coverage") or {}).get("complete")
    coverage_complete = state_complete is True and cov_complete is True
    if cfg["require_complete_coverage"] and not coverage_complete:
        raise GateError(f"review coverage is not complete (finding_state.complete={state_complete}, "
                        f"meta.coverage.complete={cov_complete}); rerun the review")
    head_tree = tree_of(root, "HEAD")
    head = git(["rev-parse", "HEAD"], root)
    superset = False
    if tree != head_tree:
        if cfg["require_exact_tree"] or commit != head:
            raise GateError(
                f"review covered tree {tree[:12]} (commit {str(commit)[:12]}) but HEAD is {head[:12]} with tree "
                f"{head_tree[:12]}. Review the commit you are pushing (commit the reviewed changes, or review "
                "again after committing), then record")
        verify_superset(root, tree, base, head)
        superset = True
    state = data.get("finding_state") or {}
    open_ids = {i if isinstance(i, str) else i.get("id") for key in ("introduced", "still_open") for i in state.get(key, [])}
    by_id = {f.get("id"): f for f in data["findings"]}
    open_findings = [
        dict({k: by_id.get(fid, {}).get(k) for k in ("title", "action_level", "category")}, id=fid)
        for fid in sorted(i for i in open_ids if i)
    ]
    return {
        "gate_version": VERSION,
        "recorded_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "run_id": run.get("id"),
        "snapshot": {"base_sha": base, "commit_sha": commit, "tree_sha": tree},
        "head_at_record": head,
        "reviewed_with_uncommitted_changes": superset,
        "coverage_complete": coverage_complete,
        "effort": run.get("effort"),
        "analysis_mode": ((data.get("meta") or {}).get("analysis") or {}).get("mode"),
        "open_findings": open_findings,
    }


def cmd_record(args: argparse.Namespace) -> int:
    root = repo_root(os.getcwd())
    cfg = load_config(root)
    if args.result_file:
        data = json.loads(Path(args.result_file).read_text(encoding="utf-8"))
        source = {"type": "result-file", "path": str(Path(args.result_file).resolve())}
    else:
        data = fetch_result(args.operation_id)
        source = {"type": "qodo review status", "operation_id": args.operation_id}
    receipt = validate_result(data, root, cfg)
    receipt["operation_id"] = args.operation_id
    receipt["source"] = source
    out_dir = receipts_dir(root)
    out_dir.mkdir(parents=True, exist_ok=True)
    if receipt["reviewed_with_uncommitted_changes"]:
        out = out_dir / f"commit-{receipt['head_at_record']}.json"
    else:
        out = out_dir / f"{receipt['snapshot']['tree_sha']}.json"
    out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"Recorded Qodo review receipt: {out}")
    try:
        allowed, message = evaluate(root, git(["rev-parse", "HEAD"], root), default_remote(root))
    except SplitRemoteError as exc:  # the receipt is valid; the default remote just cannot be judged
        print(f"{len(receipt['open_findings'])} open finding(s); could not check HEAD against the default remote: {exc}")
        return 0
    print(f"{len(receipt['open_findings'])} open finding(s); push {'allowed' if allowed else 'still blocked'}: {message}")
    return 0 if allowed else 3


def cmd_status(_: argparse.Namespace) -> int:
    root = repo_root(os.getcwd())
    sha = git(["rev-parse", "HEAD"], root)
    try:
        allowed, message = evaluate(root, sha, default_remote(root))
    except GateError as exc:
        allowed, message = False, str(exc)
    print(f"{'ALLOW' if allowed else 'BLOCK'}: {message}")
    return 0 if allowed else 1


# --------------------------------------------------------------------------- push detection

def _env_assignments(tokens: List[str]) -> List[str]:
    return [t.split("=", 1)[0] for t in tokens if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t)]


def _strip_env(tokens: List[str]) -> List[str]:
    i = 0
    while i < len(tokens) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[i]):
        i += 1
    while i < len(tokens) and tokens[i] in ("if", "then", "elif", "else", "do", "while", "until", "!", "time"):
        i += 1
    while i < len(tokens) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[i]):
        i += 1
    while i < len(tokens) and tokens[i] in ("env", "command", "exec", "nohup", "time", "sudo"):
        i += 1
        while i < len(tokens) and (tokens[i].startswith("-") or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[i])):
            i += 1
    return tokens[i:]


def _dir_for(opt: str, value: str, base: str) -> str:
    target = os.path.expanduser(value)
    target = target if os.path.isabs(target) else os.path.normpath(os.path.join(base, target))
    target = target.rstrip("/")
    if opt == "--git-dir" and os.path.basename(target) == ".git":
        return os.path.dirname(target)  # a bare repository has no work tree: repo_root() then denies
    return target


def find_pushes(command: str, cwd: str, depth: int = 0) -> List[Dict[str, Any]]:
    """Return one entry per `git push` found in a shell command line, with the directory
    it would run in. Unparseable commands that mention git and push count as a push."""
    pushes: List[Dict[str, Any]] = []
    current = cwd
    try:
        lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        all_tokens = list(lexer)
    except ValueError:
        if re.search(r"\bgit\b", command) and re.search(r"\bpush\b", command):
            return [{"cwd": cwd, "args": [], "unparsed": command}]
        return []
    segments: List[List[str]] = [[]]
    for tok in all_tokens:
        if tok and set(tok) <= set(";&|()<>"):
            if set(tok) & set("<>") and segments[-1] and segments[-1][-1].isdigit():
                segments[-1].pop()  # file-descriptor number of a redirection such as 2>&1
            segments.append([])  # operator or redirection: start a new segment
        else:
            segments[-1].append(tok)
    for raw_tokens in segments:
        raw_tokens = [t for t in raw_tokens if t not in ("{", "}")]
        tokens = _strip_env(raw_tokens)
        env_names = _env_assignments(raw_tokens[: len(raw_tokens) - len(tokens)])
        if not tokens:
            continue
        exe = os.path.basename(tokens[0])
        if exe in ("cd", "pushd") and len(tokens) > 1:
            target = os.path.expanduser(tokens[1])
            current = target if os.path.isabs(target) else os.path.normpath(os.path.join(current, target))
            continue
        if exe in SHELL_WRAPPERS and depth < 3:
            for j, tok in enumerate(tokens[1:], start=1):
                if tok.startswith("-") and "c" in tok[1:] and j + 1 < len(tokens):
                    pushes.extend(find_pushes(tokens[j + 1], current, depth + 1))
                    break
            continue
        if exe not in ("git", "git.exe"):
            continue
        i, run_dir = 1, current
        while i < len(tokens) and tokens[i].startswith("-"):
            opt = tokens[i]
            if opt in GIT_GLOBAL_OPTS_WITH_ARG and i + 1 < len(tokens):
                if opt in ("-C", "--git-dir"):  # --work-tree does not change which refs are pushed
                    run_dir = _dir_for(opt, tokens[i + 1], run_dir)
                i += 2
            elif opt.startswith("--git-dir="):
                name, value = opt.split("=", 1)
                run_dir = _dir_for(name, value, run_dir)
                i += 1
            else:
                i += 1
        if i < len(tokens) and tokens[i] == "push":
            pushes.append({"cwd": run_dir, "args": tokens[i + 1:], "env": env_names,
                           "git_opts": tokens[1:i], "command": command})
    return pushes


def push_needs_gate(args: List[str]) -> bool:
    """Dry runs and pure deletions transfer no new commits."""
    if any(a in ("-n", "--dry-run", "-d", "--delete", "-h", "--help") for a in args):
        return False
    refspecs = [a for a in args if not a.startswith("-")][1:]  # first positional = remote
    if refspecs and all(r.startswith(":") for r in refspecs):
        return False
    return True


class SplitRemoteError(GateError):
    """The remote pushes to a different URL than it fetches from."""


def require_same_push_and_fetch_url(root: str, remote: str) -> None:
    """Tracking refs describe the fetch server. If the remote pushes somewhere else, they say
    nothing about what the push server has, so refuse rather than trust them."""
    fetch = set(git(["remote", "get-url", "--all", remote], root, check=False).split())
    push = set(git(["remote", "get-url", "--push", "--all", remote], root, check=False).split())
    if fetch and push and fetch != push:
        raise SplitRemoteError(
            f"remote {remote!r} pushes to a different URL than it fetches from, so the gate cannot tell "
            "which commits the push server already has. Add the push server as its own remote, "
            "`git fetch` it, and push to that remote")


def remote_name_for(root: str, remote: str, names: Optional[List[str]] = None) -> str:
    """Map a push URL back to a configured remote with that URL, so its tracking refs apply."""
    names = names if names is not None else git(["remote"], root).split()
    if remote in names:
        return remote
    for name in names:
        urls = git(["remote", "get-url", "--all", name], root, check=False).split()
        urls += git(["remote", "get-url", "--push", "--all", name], root, check=False).split()
        if remote in urls:
            return name
    return remote


PUSH_OPTS_WITH_ARG = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}  # --signed[=x] is one token


def bypass_attempt(push: Dict[str, Any]) -> Optional[str]:
    if "--no-verify" in push.get("args", []):
        return "`--no-verify` skips the git pre-push gate"
    if "QODO_PUSH_GATE_SKIP" in push.get("env", []) or "QODO_PUSH_GATE_SKIP" in push.get("command", ""):
        return "QODO_PUSH_GATE_SKIP is reserved for a human skipping the gate"
    if any("hookspath" in o.lower() for o in push.get("git_opts", [])):
        return "overriding core.hooksPath disables the git pre-push gate"
    return None


def expand_pattern(root: str, pattern: str) -> List[str]:
    """Refs matching a refspec source with one `*`, as git push expands it."""
    full = pattern if pattern.startswith("refs/") else f"refs/heads/{pattern}"
    prefix, _, suffix = full.partition("*")
    refs = git(["for-each-ref", "--format=%(refname)", prefix.rsplit("/", 1)[0] or "refs/"], root).split()
    return [r for r in refs if r.startswith(prefix) and r.endswith(suffix) and len(r) > len(prefix) + len(suffix) - 1]


def default_push_specs(root: str, remote: str) -> List[str]:
    """What a bare `git push [remote]` sends: remote.<name>.push, else push.default."""
    configured = git(["config", "--get-all", f"remote.{remote}.push"], root, check=False).split()
    if configured:
        return configured
    mode = git(["config", "--get", "push.default"], root, check=False).strip() or "simple"
    if mode == "nothing":
        return []
    if mode == "matching":  # every local branch that already exists on the remote
        tracked = set(git(["for-each-ref", "--format=%(refname:lstrip=3)", f"refs/remotes/{remote}"], root).split())
        return [b for b in git(["for-each-ref", "--format=%(refname:short)", "refs/heads"], root).split()
                if b in tracked]
    return ["HEAD"]  # simple, current, upstream


def push_targets(root: str, args: List[str]) -> Tuple[str, List[Tuple[str, str]]]:
    """Return (remote, [(label, commit sha)]) for what `git push <args>` would send.
    Unresolvable sources raise GateError (fail closed)."""
    positionals, flags, i, repo_opt = [], set(), 0, None
    while i < len(args):
        a = args[i]
        if a == "--repo" and i + 1 < len(args):
            repo_opt = args[i + 1]
        if a.startswith("--repo="):
            repo_opt = a.split("=", 1)[1]
        if a in PUSH_OPTS_WITH_ARG:
            i += 2
            continue
        if a.startswith("-"):
            flags.add(a.split("=", 1)[0])
        else:
            positionals.append(a)
        i += 1
    remote = positionals[0] if positionals else (repo_opt or default_remote(root))
    remote = remote_name_for(root, remote)
    specs = positionals[1:]
    sources: List[str] = []
    if "--mirror" in flags:
        sources += git(["for-each-ref", "--format=%(refname)", "refs/"], root).split()
    if flags & {"--all", "--branches"}:
        sources += git(["for-each-ref", "--format=%(refname)", "refs/heads"], root).split()
    if "--tags" in flags:
        sources += git(["for-each-ref", "--format=%(refname)", "refs/tags"], root).split()
    if not specs and not flags & {"--all", "--branches", "--mirror", "--tags"}:
        specs = default_push_specs(root, remote)
    j = 0
    while j < len(specs):
        spec = specs[j].lstrip("+")
        if spec == "tag" and j + 1 < len(specs):
            sources.append(f"refs/tags/{specs[j + 1]}")
            j += 2
            continue
        src = spec.split(":", 1)[0]
        if "*" in src:
            sources += expand_pattern(root, src)
        elif src:  # an empty source is a deletion
            sources.append(src)
        j += 1
    targets = []
    for src in dict.fromkeys(sources):
        sha = resolve(root, src)
        if not sha:
            if git(["cat-file", "-t", src], root, check=False) in ("tree", "blob"):
                continue
            raise GateError(f"cannot resolve push source {src!r} to a commit")
        targets.append((src, sha))
    return remote, targets


# --------------------------------------------------------------------------- agent adapters

def may_push(raw: str) -> bool:
    """Whether hook input we could not evaluate might hold a push."""
    text = re.sub(r"[\"'\\]", "", raw)  # the shell drops quotes, so `git 'pu'sh` is a push too
    # `push` must start a word, so a folder such as github/push-service does not count
    return re.search(r"[\s,]push", text.partition("git")[2]) is not None


def require_command(command: Any) -> str:
    if not command or not isinstance(command, str):
        raise GateError("the hook input has no shell command; the agent may have changed its hook format")
    return command


def extract(agent: str, payload: Dict[str, Any]) -> Tuple[Optional[str], str]:
    """Return (shell command or None if not a shell tool, cwd) per agent contract."""
    if agent in ("claude", "codex"):
        if (payload.get("tool_name") or "Bash") not in ("Bash", "PowerShell", "shell", "exec_command"):
            return None, payload.get("cwd") or os.getcwd()
        command = (payload.get("tool_input") or {}).get("command")
        if isinstance(command, list):
            command = " ".join(shlex.quote(c) for c in command)
        return require_command(command), payload.get("cwd") or os.getcwd()
    if agent == "antigravity":
        call = payload.get("toolCall") or {}
        if (call.get("name") or "run_command") != "run_command":
            return None, payload.get("cwd") or os.getcwd()
        args = call.get("args") or {}
        cwd = args.get("Cwd") or payload.get("cwd") or (payload.get("workspacePaths") or [os.getcwd()])[0]
        return require_command(args.get("CommandLine")), cwd
    raise GateError(f"unknown agent {agent}")


def emit(agent: str, allowed: bool, reason: str) -> int:
    if agent == "antigravity":
        # Antigravity fails open on non-zero exits: a gate must exit 0 with a JSON decision.
        print(json.dumps({"decision": "allow"} if allowed else {"decision": "deny", "reason": reason}))
        return 0
    if allowed:
        return 0  # no output: normal permission flow continues
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    return 0


def deny_reason(message: str, root: Optional[str]) -> str:
    script = Path(__file__).resolve()
    where = f" in {root}" if root else ""
    return (
        f"Qodo pre-push gate blocked this push{where}: {message}.\n"
        "Required before pushing, also for small or trivial edits: use the qodo-review skill to review the commits being pushed, with its "
        "defaults: no --fast or --deep (the backend picks the effort) and honest session context. When the review "
        "completes, assess its findings, then record it with:\n"
        f"  python3 \"{script}\" record <operation-id>\n"
        f"(or `record --result-file <saved-result.json>` for a synchronous review). Run record as its own "
        "command, then retry the push in a separate command: this gate checks a command before any part of "
        "it runs, so `record ... && git push` is always blocked. Do not bypass, disable or edit this gate or its receipts; if the review "
        "cannot run, stop and tell the user why."
    )


def cmd_hook(args: argparse.Namespace) -> int:
    agent = args.agent
    data = sys.stdin.buffer.read()
    pushes: List[Dict[str, Any]] = []
    try:
        payload = json.loads(data) if data.strip() else {}
        command, cwd = extract(agent, payload)
        if not command:
            return emit(agent, True, "")
        pushes = [p for p in find_pushes(command, cwd) if p.get("unparsed") or push_needs_gate(p["args"])]
        if not pushes:
            return emit(agent, True, "")
        for push in pushes:
            root = None
            bypass = bypass_attempt(push)
            if bypass:
                return emit(agent, False, f"Qodo pre-push gate: {bypass}. Remove it and follow the review "
                                          "process; if you believe the gate is wrong, stop and ask the user.")
            try:
                root = repo_root(push["cwd"])
                remote, targets = push_targets(root, push["args"])
                allowed, message = True, ""
                for label, sha in targets:
                    allowed, message = evaluate(root, sha, remote)
                    if not allowed:
                        message = f"{message} [push source {label} -> {remote}]"
                        break
            except GateError as exc:
                allowed, message = False, str(exc)
            if not allowed:
                return emit(agent, False, deny_reason(message, root))
        return emit(agent, True, "")
    except Exception as exc:  # e.g. the agent changed its hook format: block a possible push, never other commands
        if not pushes and not may_push(data.decode("utf-8", "replace")):
            return emit(agent, True, "")
        return emit(agent, False, f"Qodo pre-push gate could not evaluate this command ({exc}). "
                                  "Stop and tell the user; do not bypass the gate.")


def cmd_git_pre_push(args: argparse.Namespace) -> int:
    if os.environ.get("QODO_PUSH_GATE_SKIP") == "1":
        print(f"{GATE_NAME}: skipped by QODO_PUSH_GATE_SKIP=1", file=sys.stderr)
        return 0
    root = repo_root(os.getcwd())
    names = git(["remote"], root).split()
    remote = remote_name_for(root, args.remote, names) if args.remote else None
    if remote not in names:
        remote = None  # an unknown URL: only the destination tip git reports counts
    else:
        try:
            require_same_push_and_fetch_url(root, remote)
        except GateError:
            remote = None  # tracking refs describe another server: trust only the tip git reports
    failures = []
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if len(parts) != 4:
            continue
        local_ref, local_sha, _remote_ref, remote_sha = parts
        if is_zero(local_sha):
            continue  # deletion
        sha = resolve(root, local_sha)  # peels annotated tags to their commit
        if not sha:
            continue  # tag of a tree or blob: no commits transferred
        try:
            allowed, message = evaluate(root, sha, remote, remote_sha)
        except GateError as exc:
            allowed, message = False, str(exc)
        if not allowed:
            failures.append(f"{local_ref}: {message}")
    if failures:
        print(f"{GATE_NAME}: push blocked.\n  " + "\n  ".join(failures), file=sys.stderr)
        print("Run the Qodo review (qodo-review skill or `qodo review`), then "
              f"`python3 \"{Path(__file__).resolve()}\" record <operation-id>`. "
              "Humans can skip once with QODO_PUSH_GATE_SKIP=1.", file=sys.stderr)
        return 1
    return 0


# --------------------------------------------------------------------------- install

MARKER = "qodo_push_gate.py"
OWNED = re.compile(r"qodo_push_gate\.py[\"']? hook --agent (claude|codex|antigravity)\b")
GIT_HOOK_HEADER = f"# generated by {GATE_NAME} install; re-run install to update, uninstall to remove"


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8-sig").strip()
    data = json.loads(text) if text else {}
    if not isinstance(data, dict):
        raise GateError(f"{path} does not contain a JSON object")
    return data


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_name(path.name + ".bak-qodo-push-gate")
        if not backup.exists():
            shutil.copy2(path, backup)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _python() -> str:
    return "python3" if os.name != "nt" else "py -3"


def _guarded(command: str, agent: str) -> str:
    """Wrap a hook command so that a gate that cannot run (missing python, moved script, crash)
    still denies a possible push, and never blocks other commands. The gate's output is held
    until it succeeds, because hosts ignore a decision that follows other text.
    POSIX shells only; Windows is not validated."""
    if os.name == "nt":
        return command
    reason = "Qodo pre-push gate failed to run; stop and tell the user (re-run its install)."
    if agent == "antigravity":
        deny: Dict[str, Any] = {"decision": "deny", "reason": reason}
        allow = f"printf '%s\\n' {shlex.quote(json.dumps({'decision': 'allow'}))}"
    else:
        deny = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": reason}}
        allow = ":"
    # Same test as may_push, for when python cannot run it.
    may_push_sh = (r"""printf '%s' "$in" | LC_ALL=C tr '\n' ' ' | LC_ALL=C tr -d "\"'\\\\" """
                   "| LC_ALL=C grep -Eq 'git.*[[:space:],]push'")
    return (f"in=$(cat); if out=$(printf '%s' \"$in\" | {command}); then [ -z \"$out\" ] || printf '%s\\n' \"$out\"; "
            f"elif {may_push_sh}; then printf '%s\\n' {shlex.quote(json.dumps(deny))}; else {allow}; fi")


def _is_ours(handler: Dict[str, Any]) -> bool:
    return bool(OWNED.search(str(handler.get("command", "")) + " " + " ".join(map(str, handler.get("args", [])))))


def _strip_ours(groups: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    kept = []
    for group in groups:
        hooks = [h for h in group.get("hooks", []) if not _is_ours(h)]
        if hooks:
            kept.append({**group, "hooks": hooks})
        elif not group.get("hooks"):
            kept.append(group)
    return kept


def _agy_entry_is_ours(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    handlers = [h for groups in entry.values() if isinstance(groups, list)
                for g in groups if isinstance(g, dict) for h in g.get("hooks", [])]
    return bool(handlers) and all(_is_ours(h) for h in handlers)


def script_destination(scope: str, root: Optional[str]) -> Path:
    base = (Path(root) / ".qodo") if scope == "project" else Path.home() / ".qodo"
    return base / "push-gate" / MARKER


def agent_config_path(agent: str, scope: str, root: Optional[str]) -> Path:
    home = Path.home()
    project = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json", "antigravity": ".agents/hooks.json"}
    if scope == "project":
        return Path(root) / project[agent]
    return {"claude": home / ".claude" / "settings.json",
            "codex": Path(os.environ.get("CODEX_HOME", home / ".codex")) / "hooks.json",
            "antigravity": home / ".gemini" / "config" / "hooks.json"}[agent]


def gate_present(agent: str, data: Dict[str, Any]) -> bool:
    if agent == "antigravity":
        return _agy_entry_is_ours(data.get(GATE_NAME))
    return any(_is_ours(h) for g in data.get("hooks", {}).get("PreToolUse", []) for h in g.get("hooks", []))


def plan_install(agent: str, scope: str, root: Optional[str], script_path: Path) -> Tuple[Path, Dict[str, Any]]:
    path = agent_config_path(agent, scope, root)
    quoted = shlex.quote(str(script_path))
    if agent == "claude":
        command = (f'{_python()} "$CLAUDE_PROJECT_DIR/.qodo/push-gate/{MARKER}" hook --agent claude'
                   if scope == "project" else f"{_python()} {quoted} hook --agent claude")
        data = _load_json(path)
        hooks = data.setdefault("hooks", {})
        groups = _strip_ours(hooks.get("PreToolUse", []))
        groups.append({"matcher": "Bash|PowerShell", "hooks": [
            {"type": "command", "command": _guarded(command, agent), "timeout": 30}]})
        hooks["PreToolUse"] = groups
        return path, data
    if agent == "codex":
        command = (f'{_python()} "$(git rev-parse --show-toplevel)/.qodo/push-gate/{MARKER}" hook --agent codex'
                   if scope == "project" else f"{_python()} {quoted} hook --agent codex")
        data = _load_json(path)
        hooks = data.setdefault("hooks", {})
        groups = _strip_ours(hooks.get("PreToolUse", []))
        groups.append({"matcher": "^Bash$", "hooks": [{
            "type": "command", "command": _guarded(command, agent), "timeout": 30,
            "statusMessage": "Qodo pre-push gate"}]})
        hooks["PreToolUse"] = groups
        return path, data
    if agent == "antigravity":
        # Hook processes do not reliably start in the workspace, so always use an absolute path.
        command = f"{_python()} {quoted} hook --agent antigravity"
        data = _load_json(path)
        if GATE_NAME in data and not _agy_entry_is_ours(data[GATE_NAME]):
            raise GateError(f"{path} already has a hook named {GATE_NAME!r} that this installer did not create")
        data[GATE_NAME] = {"PreToolUse": [{"matcher": "run_command", "hooks": [
            {"type": "command", "command": _guarded(command, agent), "timeout": 30}]}]}
        return path, data
    raise GateError(f"unknown agent {agent}")


def install_script(dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = Path(__file__).resolve()
    if src != dest.resolve():
        shutil.copy2(src, dest)
    dest.chmod(dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return dest


def git_hook_path(root: str) -> Path:
    hooks_dir = git(["rev-parse", "--git-path", "hooks"], root)
    return (Path(hooks_dir) if os.path.isabs(hooks_dir) else Path(root) / hooks_dir) / "pre-push"


def git_hook_body(script_path: Path) -> str:
    return f'#!/bin/sh\n{GIT_HOOK_HEADER}\nexec {_python()} {shlex.quote(str(script_path))} git-pre-push "$@"\n'


def git_hook_is_ours(hook: Path) -> bool:
    lines = hook.read_text(encoding="utf-8", errors="replace").splitlines()
    return len(lines) == 3 and lines[1] == GIT_HOOK_HEADER and lines[2].endswith(' git-pre-push "$@"')


def install_git_hook(root: str, script_path: Path) -> Optional[Path]:
    hook = git_hook_path(root)
    if hook.exists() and not git_hook_is_ours(hook):
        print(f"git: {hook} already exists and was not generated by this installer; left it unchanged. "
              f"To add the backstop, call `{_python()} {shlex.quote(str(script_path))} git-pre-push \"$@\"` "
              "from it (pass stdin through).", file=sys.stderr)
        return None
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(git_hook_body(script_path), encoding="utf-8")
    hook.chmod(0o755)
    return hook


def cmd_install(args: argparse.Namespace) -> int:
    git_hook = args.scope == "project" and not args.no_git_hook
    root = repo_root(os.getcwd()) if args.scope == "project" else None
    dest = script_destination(args.scope, root)
    plans = [(agent, *plan_install(agent, args.scope, root, dest)) for agent in args.agent]  # validate first
    if args.dry_run:
        for agent, path, data in plans:
            print(f"--- {agent}: would write {path}\n{json.dumps(data, indent=2)}")
        print(f"--- would copy the gate to {dest}")
        if git_hook:
            print(f"--- would write git pre-push hook {git_hook_path(root)} (unless a foreign hook exists)")
        return 0
    install_script(dest)
    for agent, path, data in plans:
        _write_json(path, data)
        print(f"{agent}: wrote {path}")
    if git_hook:
        hook = install_git_hook(root, dest)
        if hook:
            print(f"git: wrote {hook} (humans can skip once with QODO_PUSH_GATE_SKIP=1)")
    print(f"gate script: {dest}")
    if "codex" in args.agent:
        print("codex: open /hooks in Codex and trust the new hook; untrusted hooks are skipped.")
    print("Restart the agent session so it loads the hook.")
    return 0


def agents_still_gated(scope: str, root: Optional[str]) -> List[str]:
    return [a for a in ("claude", "codex", "antigravity")
            if gate_present(a, _load_json(agent_config_path(a, scope, root)))]


def cmd_uninstall(args: argparse.Namespace) -> int:
    root = repo_root(os.getcwd()) if args.scope == "project" else None
    for agent in args.agent:
        path = agent_config_path(agent, args.scope, root)
        if not path.exists():
            continue
        data = _load_json(path)
        if agent == "antigravity":
            if _agy_entry_is_ours(data.get(GATE_NAME)):
                data.pop(GATE_NAME)
        else:
            hooks = data.get("hooks", {})
            hooks["PreToolUse"] = _strip_ours(hooks.get("PreToolUse", []))
            if not hooks["PreToolUse"]:
                hooks.pop("PreToolUse")
        _write_json(path, data)
        print(f"{agent}: removed gate from {path}")
    if root:
        hook = git_hook_path(root)
        if hook.exists() and git_hook_is_ours(hook):
            if agents_still_gated("project", root):
                print(f"git: kept {hook}; other agents in this project still use the gate")
            else:
                hook.unlink()
                print(f"git: removed {hook}")
    script = script_destination(args.scope, root)
    if script.exists() and not agents_still_gated(args.scope, root):
        script.unlink()
        try:
            script.parent.rmdir()  # only if empty
        except OSError:
            pass
        print(f"gate script: removed {script}")
    return 0


# --------------------------------------------------------------------------- main

def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog=GATE_NAME, description=__doc__.split("\n\n")[0])
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("hook"); p.add_argument("--agent", required=True, choices=["claude", "codex", "antigravity"])
    p.set_defaults(func=cmd_hook)
    p = sub.add_parser("record"); g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("operation_id", nargs="?"); g.add_argument("--result-file")
    p.set_defaults(func=cmd_record)
    p = sub.add_parser("status"); p.set_defaults(func=cmd_status)
    p = sub.add_parser("git-pre-push"); p.add_argument("remote", nargs="?"); p.add_argument("url", nargs="?")
    p.set_defaults(func=cmd_git_pre_push)
    for name, func in (("install", cmd_install), ("uninstall", cmd_uninstall)):
        p = sub.add_parser(name)
        p.add_argument("--agent", action="append", required=True, choices=["claude", "codex", "antigravity"])
        p.add_argument("--scope", choices=["project", "user"], default="project")
        if name == "install":
            p.add_argument("--no-git-hook", action="store_true",
                           help="skip the git pre-push backstop (installed by default for project scope)")
            p.add_argument("--dry-run", action="store_true")
        p.set_defaults(func=func)
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        return args.func(args)
    except GateError as exc:
        print(f"{GATE_NAME}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
