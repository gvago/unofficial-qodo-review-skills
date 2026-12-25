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
    return {"title": title, "mergedAt": EARLY, "author": user(name), "reviews": {"nodes": []}}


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
                  "commits": connection(), "files": connection({"path": "new.py"}),
                  "reviewRequests": connection({"requestedReviewer": user("pending")}),
                  "reviews": connection({"author": user("already")}),
                  "assignees": connection(user("assignee"))}

        def run(args, **kwargs):
            if args[0] == "gh":
                self.assertEqual(args[:3], ("gh", "api", "graphql"))
                self.assertNotIn("mutation", args[-1])
                if "reviewRequests" in args[-1]:
                    data = {"pullRequest": target}
                elif "p1:" in args[-1]:
                    data = {"p1": prior("expert")}
                else:
                    data = {"pullRequests": connection()}
                data = {"data": {"repository": data}}
            else:
                self.assertEqual(args[:3], ("qodo", "read", "pull-request"))
                if "--file-path=new.py" in args:
                    return subprocess.CompletedProcess(args, 1, '{"error":{"code":"MT-NOT-FOUND"}}')
                names = ["expert"] if args[3] == "similar" else [
                    "pending", "already", "assignee", "author", "future"]
                data = {"pull_requests": [{"metadata": {
                    "merged_at": DATE if name == "future" else EARLY, "author_login": name,
                    "url": f"https://github.com/a/b/pull/{i}"}}
                    for i, name in enumerate(names, 1)]}
            return subprocess.CompletedProcess(args, 0, "notice\n" + json.dumps(data))

        with patch("subprocess.run", side_effect=run):
            result = e.collect("a/b", 99, ["consumer.py"])
            self.assertEqual([x["login"] for x in result], ["expert"])
            target["reviews"]["pageInfo"]["hasNextPage"] = True
            with self.assertRaises(ValueError):
                e.collect("a/b", 99, [])

    def test_failures_are_not_empty_results(self):
        for response in ['{"error":{"code":"DENIED"}}', '{"qar_operation_result_truncated":true}',
                         'invalid', '{"errors":[{"message":"bad"}]}']:
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, response)):
                with self.assertRaises(ValueError):
                    e.execute("qodo")


if __name__ == "__main__":
    unittest.main()
