#!/usr/bin/env python3
"""Lint a Qodo review skill: frontmatter, description gate, check structure, leaked eval files.

Usage: lint_review_skill.py path/to/SKILL.md [...]   exit 1 on any error
       lint_review_skill.py --selftest
Needs PyYAML (pip install pyyaml).
"""
import os
import re
import sys

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is required: pip install pyyaml")

CHECK_HEAD = re.compile(r"^###\s+([A-Z][A-Z0-9]*-?\d+[a-z]?)[.:]\s", re.M)
EVAL_NAMES = re.compile(r"(^|/)(evals?|expected|answers?|fixtures?|scor(e|ing)|results?)(/|\.|_|$)", re.I)


def lint(text, folder=None):
    errors, warnings = [], []
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return ["no YAML frontmatter at the top of the file"], warnings
    raw = m.group(1)
    try:
        fm = yaml.safe_load(raw) or {}
    except yaml.YAMLError as e:
        return [f"frontmatter is not valid YAML: {e}".splitlines()[0]], warnings
    if not fm.get("name"):
        errors.append("frontmatter has no name")
    desc = fm.get("description")
    if not isinstance(desc, str) or not desc.strip():
        errors.append("frontmatter has no description")
        desc = ""
    line = next((l for l in raw.splitlines() if l.startswith("description:")), "")
    if re.match(r"description:\s*[>|]", line):
        errors.append("description is folded/block YAML; use one double-quoted line")
    elif line and not re.match(r'description:\s*"', line):
        warnings.append("description is not double-quoted")
    is_review = (fm.get("metadata") or {}).get("variant", "review") == "review"
    if desc:
        low = desc.lower()
        if not low.startswith("use when"):
            warnings.append('description should start with "Use when" + the kind of diff')
        if "skip" not in low and "not for" not in low:
            errors.append("description has no skip condition")
        if is_review and "?" not in desc and "answers" not in low:
            warnings.append("description states no review question")
        if len(desc) > 1000:
            warnings.append(f"description is {len(desc)} chars; keep it under ~900")
    body = text[m.end():]
    if is_review:
        heads = CHECK_HEAD.findall(body)
        if not heads:
            errors.append('no checks found (expected headings like "### TF1. Name")')
        sections = CHECK_HEAD.split(body)[1:]
        for cid, sec in zip(sections[0::2], sections[1::2]):
            sec = re.split(r"^#{2,3}\s", sec, maxsplit=1, flags=re.M)[0]
            for part in ("**Check:**", "**How to find:**", "**Consequence:**"):
                if part not in sec:
                    errors.append(f"{cid}: missing {part}")
        if not re.search(r"^##\s+What NOT to flag", body, re.M | re.I):
            errors.append('no "What NOT to flag" section')
        if re.search(r"judge\s+from\s+the\s+changed\s+lines\s+alone|only\s+the\s+diff\s+hunk", body, re.I):
            warnings.append("body tells the reviewer not to read beyond the diff; anchor on changed lines instead")
    if folder:
        for root, _, files in os.walk(folder):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), folder)
                if EVAL_NAMES.search(rel):
                    errors.append(f"evaluation material inside the skill folder: {rel}")
    return errors, warnings


def selftest():
    good = ('---\nname: x\ndescription: "Use when a diff adds Y. Answers: is Y safe? Flags Z. Skip for docs."\n'
            "metadata:\n  variant: review\n---\n# X\n### X1. Thing\n- **Check:** must.\n"
            "- **How to find:** grep.\n- **Consequence:** breaks → action required.\n## What NOT to flag\n- a\n")
    assert lint(good) == ([], []), lint(good)
    e, _ = lint(good.replace('"Use when', "Use when").replace("Answers: ", "Answers "))
    assert e == [], e  # unquoted but colon-free still parses
    e, _ = lint(good.replace('description: "Use when a diff adds Y. Answers: is Y safe? Flags Z. Skip for docs."',
                             "description: Use when a diff: adds Y"))
    assert e and "not valid YAML" in e[0], e
    e, _ = lint(good.replace('description: "Use', 'description: >\n  "Use'))
    assert any("folded" in x for x in e), e
    e, _ = lint(good.replace("- **How to find:** grep.\n", ""))
    assert e == ["X1: missing **How to find:**"], e
    e, _ = lint(good.replace(" Skip for docs.", ""))
    assert e == ["description has no skip condition"], e
    e, _ = lint(good.replace("## What NOT to flag", "## Notes"))
    assert e == ['no "What NOT to flag" section'], e
    e, _ = lint(good.replace("### X1. Thing", "### SEC-1: Thing"))
    assert e == [], e
    e, _ = lint(good.replace("### X1. Thing", "### A11Y-12: Thing").replace("- **How to find:** grep.\n", ""))
    assert e == ["A11Y-12: missing **How to find:**"], e
    assert EVAL_NAMES.search("evals/evals.json") and not EVAL_NAMES.search("references/rules.md")
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
        sys.exit(0)
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    failed = False
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as fh:
            errs, warns = lint(fh.read(), os.path.dirname(os.path.abspath(path)))
        for w in warns:
            print(f"{path}: warning: {w}")
        for e in errs:
            print(f"{path}: error: {e}")
        failed |= bool(errs)
        if not errs:
            print(f"{path}: ok")
    sys.exit(1 if failed else 0)
