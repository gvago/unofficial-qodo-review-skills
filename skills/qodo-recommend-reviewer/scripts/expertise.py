"""Read-only shortlist of additional reviewers. Python 3.10+, gh and Qodo CLI."""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction

REVIEW_FIELDS = """title mergedAt author{login __typename}
reviews(first:50){pageInfo{hasNextPage} nodes{author{login __typename} state submittedAt comments{totalCount}}}"""
TARGET = """author{login} createdAt title
commits(first:1){nodes{commit{messageHeadline}}}
files(first:20){nodes{path}}
reviewRequests(first:100){pageInfo{hasNextPage} nodes{requestedReviewer{... on User{login}}}}
reviews(first:100){pageInfo{hasNextPage} nodes{author{login}}}
assignees(first:100){pageInfo{hasNextPage} nodes{login}}"""


def before(value, cutoff):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) < datetime.fromisoformat(
        cutoff.replace("Z", "+00:00"))


def reviewers(pr, inline=False):
    """Count each person at most once per prior PR."""
    seen = set()
    for review in pr["reviews"]["nodes"]:
        user = review["author"]
        if not user or user["__typename"] != "User" or (
            pr["author"] and user["login"].casefold() == pr["author"]["login"].casefold()
        ):
            continue
        if not review["submittedAt"] or before(pr["mergedAt"], review["submittedAt"]):
            continue
        state = review["state"]
        commented = review["comments"]["totalCount"] > 0
        if state not in {"APPROVED", "CHANGES_REQUESTED", "COMMENTED"} or (inline and not commented):
            continue
        key = user["login"].casefold()
        if key not in seen:
            seen.add(key)
            yield user["login"]


def normalize(word):
    # Keep ambiguous endings conservative (e.g. caches, cookies, releases).
    if word in {"statuses", "buses", "bonuses", "aliases"} or word.endswith(
        ("sses", "xes", "shes", "tches", "nches")
    ):
        return word[:-2]
    # Keep at least three letters when replacing -ies with -y (ties -> tie, tries -> try).
    if len(word) >= 5 and word.endswith(("cies", "ries", "ties")):
        return word[:-3] + "y"
    if word.endswith("s") and not word.endswith(("us", "ss", "is")):
        return word[:-1]
    return word


def topics(title):
    # A retrieval score alone can promote e.g. an unrelated revert.
    generic = """
        the and for from with that this into when before after only use adding add
        fix feat chore refactor test tests update support prevent allow handle keep
        change changes remove ensure make new avoid implement improve more issue
        review reviews agent agentic qodo pull request bug revert merge
    """.split()
    words = re.findall(r"[a-z][a-z0-9]{2,}", title.casefold())
    return set(map(normalize, words)) - set(map(normalize, generic))


def shortlist(excluded, files, similar, recent, related=(), *, query, outside_files=False):
    """Each file/related record is (login, PR number, path). Similar PRs are ordered."""
    blocked = {name.casefold() for name in excluded if name}
    evidence = defaultdict(list)
    scores = defaultdict(Counter)
    names = {}

    def record(user, signal, number, reason, weight=1):
        if not user or not re.fullmatch(r"[A-Za-z0-9_-]+", user):
            return
        key = user.casefold()
        if key in blocked or key.endswith(("-bot", "_bot")):
            return
        names[key] = user
        scores[signal][key] += weight
        if reason:
            evidence[key].append((signal, number, reason))

    for signal, rows in (("file", files), ("dependency", related)):
        for user, number, path in dict.fromkeys(map(tuple, rows)):
            record(user, signal, number, f"Changed {path}")
    seen = set()
    for number, pr in similar:
        if number in seen:
            continue
        overlap = topics(query) & topics(pr["title"])
        if not overlap:
            continue
        seen.add(number)
        weight = Fraction(1, len(seen))
        topic = ", ".join(sorted(overlap)[:3])
        author = pr["author"]
        if author and author["__typename"] == "User":
            record(author["login"], "similar", number, f"Authored a related PR ({topic}): " + pr["title"], weight)
        for user in reviewers(pr, inline=True):
            record(user, "discussion", number, f"Left inline feedback ({topic}): " + pr["title"], weight)
    for number, users in recent.items():
        for user in set(users):
            record(user, "recent", number, None)

    # Reciprocal ranks prevent high-volume review activity from swamping file evidence.
    ranks = {}
    for signal, counts in scores.items():
        # Competition ranks: two leaders tie for first, the next score is third.
        weights = {}
        for i, score in enumerate(sorted(counts.values(), reverse=True), 1):
            weights.setdefault(score, Fraction(1, i))
        ranks[signal] = {k: weights[score] for k, score in counts.items()}

    def strength(k, signals):
        return sum(ranks.get(s, {}).get(k, 0) for s in signals)

    def domain(k):
        return strength(k, ("similar", "discussion", "dependency"))

    def overall(k):
        return strength(k, ("file", "recent")) + domain(k)

    candidates = sorted(evidence, key=lambda k: (overall(k), k), reverse=True)
    # Optionally prefer a specialist absent from the entire file history sample.
    local = set(ranks.get("file", {}))
    specialists = [k for k in candidates if outside_files and k not in local and domain(k)]
    if specialists:
        best = max(specialists, key=lambda k: (
            strength(k, ("similar", "discussion")), domain(k), overall(k)))
    else:
        best = max(candidates, key=domain, default=None)
    if best and domain(best):
        if candidates.index(best) > 1:
            candidates.remove(best)
            candidates.insert(1, best)

    result = []
    for key in candidates[:3]:
        sources = {}
        for signal, number, reason in evidence[key]:
            sources.setdefault(signal, {"kind": signal, "pr": number, "reason": reason})
        result.append({"login": names[key], "evidence": list(sources.values())})
    return result


def execute(*args):
    proc = subprocess.run(args, capture_output=True, text=True, timeout=90)
    output = proc.stdout.strip()
    if args[0] == "qodo":
        # Accept notice/trace lines around one complete, possibly pretty-printed
        # object. Never recover a nested object from a malformed envelope.
        start = output.find("{")
        end = output.rfind("}") + 1
        if start < 0 or end <= start:
            raise ValueError("Qodo returned no JSON object")
        prefix, suffix = output[:start], output[end:]
        if (prefix and not prefix.endswith("\n")) or (suffix and not suffix.startswith("\n")):
            raise ValueError("Unexpected text on the Qodo payload line")
        for line in (prefix + "\n" + suffix).splitlines():
            try:
                json.loads(line)
            except json.JSONDecodeError:
                continue
            raise ValueError("Multiple JSON values in Qodo output")
        if re.search(r"(?m)^\s*(?:[{}\]]|\[(?![A-Za-z]+\]))", prefix + "\n" + suffix):
            raise ValueError("Ambiguous Qodo output")
        output = output[start:end]
    data = json.loads(output)
    if not isinstance(data, dict):
        raise ValueError(f"{args[0]} returned no JSON object")
    code = (data.get("error") or {}).get("code") or data.get("code")
    if args[0] == "qodo" and code == "MT-NOT-FOUND" and not data.get("qar_operation_result_truncated"):
        return {"pull_requests": []}
    if (proc.returncode or code or data.get("error") or data.get("errors")
            or data.get("qar_operation_result_truncated")):
        raise ValueError(f"{args[0]} lookup failed ({code or 'invalid or incomplete response'})")
    return data


def github(repo, fields):
    owner, name = repo.split("/")
    query = f'{{repository(owner:"{owner}",name:"{name}"){{{fields}}}}}'
    return execute("gh", "api", "graphql", "--hostname", "github.com", "-f", "query=" + query)["data"]["repository"]


def history(repo, operation, cutoff, *options):
    data = execute("qodo", "read", "pull-request", operation, "--repo", repo, *options, "--json")
    if not isinstance(data["pull_requests"], list):
        raise ValueError("Invalid Qodo history")
    for row in data["pull_requests"]:
        meta = row["metadata"]
        if not before(meta["merged_at"], cutoff):
            continue
        prefix = "https://github.com/" + repo + "/pull/"
        match = re.fullmatch(re.escape(prefix) + r"([1-9][0-9]*)", meta["url"], re.I)
        if not match:
            raise ValueError("Unexpected repository or PR URL")
        yield meta["author_login"], int(match[1])


def collect(repo, number, related, outside_files=False, exclude=()):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII) or number <= 0:
        raise ValueError("Expected owner/repo and a positive PR number")
    target = github(repo, f"pullRequest(number:{number}){{{TARGET}}}")["pullRequest"]
    if not target or not target["author"]:
        raise ValueError("Cannot establish the PR author")
    excluded = [target["author"]["login"], *exclude]
    for field in ("reviewRequests", "reviews", "assignees"):
        group = target[field]
        if group["pageInfo"]["hasNextPage"]:
            raise ValueError("Incomplete participant list")
        for node in group["nodes"]:
            user = node.get("requestedReviewer", node.get("author", node))
            if user and user.get("login"):
                excluded.append(user["login"])

    cutoff = target["createdAt"]
    commits = target["commits"]["nodes"]
    headline = commits[0]["commit"]["messageHeadline"][:240] if commits else ""
    query = headline if topics(headline) else target["title"][:240]
    ids = dict.fromkeys(n for _, n in history(
        repo, "similar", cutoff, "--query=" + query, "--similarity-top-k", "12")) if topics(query) else {}
    details = github(repo, " ".join(
        f"p{n}:pullRequest(number:{n}){{{REVIEW_FIELDS}}}" for n in ids)) if ids else {}
    similar = [(n, details[f"p{n}"]) for n in ids if details[f"p{n}"]
               and details[f"p{n}"]["mergedAt"] and before(details[f"p{n}"]["mergedAt"], cutoff)]

    def authors(paths):
        return [(user, n, path) for path in paths for user, n in history(
            repo, "by-file", cutoff, "--file-path=" + path, "--limit", "20")]

    paths = list(dict.fromkeys(f["path"] for f in target["files"]["nodes"]))
    dependencies = [p for p in dict.fromkeys(related) if p not in paths][:4]
    files = authors(paths)
    related_files = authors(dependencies)
    recent = {}
    sampled = dict(similar)
    if similar or files or related_files:
        pool = github(repo, """pullRequests(first:60, states:MERGED,
            orderBy:{field:CREATED_AT,direction:DESC}){nodes{number """ + REVIEW_FIELDS + "}}")
        prior = [p for p in pool["pullRequests"]["nodes"] if p["author"]
                 and p["author"]["__typename"] == "User" and before(p["mergedAt"], cutoff)]
        for pr in sorted(prior, key=lambda p: p["mergedAt"], reverse=True)[:30]:
            sampled[pr["number"]] = pr
            recent[pr["number"]] = list(reviewers(pr))
    capped = [f"#{n}" for n, pr in sampled.items() if pr["reviews"]["pageInfo"]["hasNextPage"]]
    if capped:
        print("Only the first 50 historical reviews were sampled for " + ", ".join(capped),
              file=sys.stderr)
    return shortlist(excluded, files, similar, recent, related_files, query=query,
                     outside_files=outside_files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("number", type=int)
    parser.add_argument("--related", action="append", default=[], help="Verified dependency path (up to 4)")
    parser.add_argument("--outside-files", action="store_true",
                        help="Prefer one specialist outside the sampled file authors")
    parser.add_argument("--exclude", action="append", default=[],
                        help="Additional login to exclude, e.g. a service account")
    args = parser.parse_args()
    try:
        result = collect(args.repo, args.number, args.related, args.outside_files, args.exclude)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as exc:
        print(f"Cannot establish reviewer evidence: {exc}", file=sys.stderr)
        return 1
    for person in result:
        for item in person["evidence"]:
            item["url"] = f'https://github.com/{args.repo}/pull/{item["pr"]}'
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
