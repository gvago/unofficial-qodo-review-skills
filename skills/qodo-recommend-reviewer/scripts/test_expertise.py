import io
import json
import subprocess
import unittest
from unittest.mock import patch

import expertise as e

DATE = "2025-05-01T00:00:00Z"
EARLY = "2025-04-01T00:00:00Z"


def user(name):
    return {"login": name, "__typename": "User"}


def prior(name, title="Adjust request timeouts"):
    return {"title": title, "mergedAt": EARLY, "author": user(name), "reviews": {"nodes": [], "pageInfo": {"hasNextPage": False}}}


def review(name, comments=1):
    return {"author": user(name), "submittedAt": EARLY, "state": "APPROVED",
            "comments": {"totalCount": comments}}


class ExpertiseTest(unittest.TestCase):
    def test_no_frequency_only_and_unrelated_revert(self):
        self.assertEqual(e.shortlist([], [], [(2, prior("a", "Revert auth bootstrap"))],
                                     {1: ["a"]}, query="Fix timeouts"), [])

    def test_distinct_source_and_exclusions(self):
        pr = prior("author")
        pr["reviews"]["nodes"] = [review("specialist"), review("approved", 0),
                                  review("author"), review("Late") | {"submittedAt": DATE}]
        result = e.shortlist(["AUTHOR", "assigned"],
                             [("assigned", 3, "a"), ("ci[bot]", 4, "a")],
                             [(1, pr), (1, pr)], {7: ["approved"]}, query="Fix timeout")
        self.assertEqual([x["login"] for x in result], ["specialist"])
        self.assertEqual(result[0]["evidence"][0]["kind"], "discussion")

    def test_optional_outside_files(self):
        files = [(u, i, "api.py") for i, u in enumerate(["local", "dev", "owner"], 1)]
        same = [(10, prior("local")), (11, prior("new"))]
        result = e.shortlist([], files, same, {12: ["dev", "owner"]},
                             query="timeout", outside_files=True)
        self.assertIn("new", [x["login"] for x in result[:2]])
        self.assertEqual(len(result), 3)

    def test_related_path_can_support_a_new_file(self):
        result = e.shortlist([], [], [], {}, [("reader", 8, "consumer.py")], query="new")
        self.assertEqual(result[0]["evidence"][0]["kind"], "dependency")

    def test_live_composition_read_only(self):
        def connection(*nodes):
            return {"nodes": nodes, "pageInfo": {"hasNextPage": False}}

        target = {"title": "timeout", "author": user("author"), "createdAt": DATE,
                  "commits": connection({"commit": {"messageHeadline": "Fix"}}), "files": connection({"path": "new.py"}),
                  "reviewRequests": connection({"requestedReviewer": user("pending")}),
                  "reviews": connection({"author": user("already")}),
                  "assignees": connection(user("assignee"))}

        def run(args, **kwargs):
            if args[0] == "gh":
                self.assertEqual(args[:3], ("gh", "api", "graphql"))
                self.assertEqual(args[3:5], ("--hostname", "github.com"))
                self.assertNotIn("mutation", args[-1])
                if "reviewRequests" in args[-1]:
                    data = {"pullRequest": target}
                elif "p1:" in args[-1]:
                    data = {"p1": prior("expert")}
                    data["p1"]["reviews"]["pageInfo"]["hasNextPage"] = True
                else:
                    data = {"pullRequests": connection()}
                data = {"data": {"repository": data}}
            else:
                self.assertEqual(args[:3], ("qodo", "read", "pull-request"))
                if args[3] == "similar":
                    self.assertIn("--query=timeout", args)
                if "--file-path=new.py" in args:
                    return subprocess.CompletedProcess(args, 1, 'notice\n{"error":{"code":"MT-NOT-FOUND"}}\ntrace')
                names = ["expert"] if args[3] == "similar" else [
                    "pending", "already", "assignee", "author", "future"]
                data = {"pull_requests": [{"metadata": {
                    "merged_at": DATE if name == "future" else EARLY, "author_login": name,
                    "url": f"https://github.com/a/b/pull/{i}"}}
                    for i, name in enumerate(names, 1)]}
            output = json.dumps(data, indent=2)
            if args[0] == "qodo":
                output = "[INFO] notice\n" + output + "\ntrace abc123"
            return subprocess.CompletedProcess(args, 0, output)

        with patch("subprocess.run", side_effect=run):
            with patch("sys.stderr", new_callable=io.StringIO) as err:
                result = e.collect("a/b", 99, ["consumer.py"])
                self.assertIn("first 50 historical reviews were sampled for #1", err.getvalue())
            self.assertEqual([x["login"] for x in result], ["expert"])
            target["reviews"]["pageInfo"]["hasNextPage"] = True
            with self.assertRaises(ValueError):
                e.collect("a/b", 99, [])

    def test_unique_reviewers_and_text_only(self):
        pr = prior("owner")
        pr["reviews"]["nodes"] = [
            review("alice", 0) | {"state": "COMMENTED"},
            review("dismissed") | {"state": "DISMISSED"},
            review("bob", 0), review("Bob"), review("bob"),
        ]
        self.assertEqual(list(e.reviewers(pr)), ["alice", "bob"])
        self.assertEqual(list(e.reviewers(pr, inline=True)), ["Bob"])

    def test_generic_plural_overlap(self):
        pr = prior("dev", "Fix agents and queues")
        pr["reviews"]["nodes"] = [review("reader")]
        self.assertEqual(e.shortlist([], [], [(2, pr)], {}, query="Agents and timeouts"), [])
        self.assertFalse(e.topics("Fixes tests for agents and reviews"))

    def test_ties_use_evidence_before_login(self):
        for active, other in [("aaa", "zzz"), ("zzz", "aaa")]:
            files = [(active, 1, "a"), (other, 2, "a")]
            result = e.shortlist([], files, [], {3: ["other1"], 4: ["other1", active]}, query="")
            self.assertEqual(result[0]["login"], active)

    def test_equal_reciprocals_preserve_recent_boost(self):
        # 1/2 + 1/12 == 1/3 + 1/4. A small recent boost should break the tie.
        names = {2: "alice", 12: "alice", 3: "bob", 4: "bob"}
        similar = [(i, prior(names.get(i, "owner"))) for i in range(1, 13)]
        active = list("abcdef")
        recent = {20: active, 21: active + ["bob"]}
        result = e.shortlist([], [], similar, recent, query="timeout")
        self.assertEqual([r["login"] for r in result], ["owner", "bob", "alice"])

    def test_topic_variants_retain_inline_feedback(self):
        for singular, plural in [("status", "statuses"), ("class", "classes"),
                                 ("branch", "branches"), ("policy", "policies")]:
            pr = prior("owner", "Fix " + singular)
            pr["reviews"]["nodes"] = [review("reader")]
            result = e.shortlist(["owner"], [], [(1, pr)], {}, query="Fix " + plural)
            self.assertEqual([r["login"] for r in result], ["reader"], plural)

    def test_short_plural_preserves_author_and_reviewer(self):
        for singular, plural in [("tie", "ties"), ("try", "tries"), ("retry", "retries")]:
            pr = prior("writer", f"Fix {singular} handling")
            pr["reviews"]["nodes"] = [review("reader")]
            for title, query in [(pr["title"], f"Fix {plural}"), (f"Fix {plural}", pr["title"])]:
                result = e.shortlist([], [], [(1, dict(pr, title=title))], {}, query=query)
                self.assertEqual({r["login"] for r in result}, {"reader", "writer"}, query)

    def test_invalid_envelopes(self):
        good = '{"pull_requests":[]}'
        for value in [good + "\n" + good, "[\n" + good + "\n]", good + "garbage",
                      '{"oops":\n' + good, good + "\n[]", good + "\n{",
                      good + "\n[null]", "[false]\n" + good, good + "\ntrue",
                      '"notice"\n' + good, good + "\n42"]:
            with self.subTest(value=value), patch(
                "subprocess.run", return_value=subprocess.CompletedProcess([], 0, value)
            ), self.assertRaises(ValueError):
                e.execute("qodo")

    def test_failures_are_not_empty_results(self):
        for response in ['{"error":{"code":"DENIED"}}', '{"qar_operation_result_truncated":true}',
                         'invalid', '{"errors":[{"message":"bad"}]}']:
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, response)):
                with self.assertRaises(ValueError):
                    e.execute("qodo")


if __name__ == "__main__":
    unittest.main()
