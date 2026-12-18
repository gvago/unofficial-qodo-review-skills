---
name: commit-message-review
description: "Use when a PR diff or Gerrit change with a visible commit message is reviewed, whatever the code changes. Answers: does the commit message truthfully and completely describe what this diff does? Flags claim/code mismatches (the message says fix, the diff adds a feature, or describes a change the diff does not contain), user-visible behavior changes the message never mentions (changed defaults, removed or renamed flags, altered output or errors, new or removed endpoints or commands), vague messages on non-trivial diffs, and ticket or issue ids whose project or stated subject does not fit the changed code. Evidence is the commit message itself, quoted, against the changed lines. Skip when no commit message is visible, and for wording, grammar or formatting of an accurate message."
license: Apache-2.0
metadata:
  author: gvago
  variant: review
  version: 2.0.0
---

# commit-message-review

A review lens for one question: **does the commit message truthfully and
completely describe what this diff does?** It verifies the commit message
against the diff. Trust nothing the message says until the diff proves it. It
supplies review criteria; it runs no tools.

## How to apply

1. Run every check below (M1–M4). Quote the check's **Check** line as the
   guidance behind each finding and give its ID.
2. Read the full commit message: subject, body, and trailers (Fixes:, Bug:,
   Issue:, ticket ids). Then read the whole diff, not just one hunk, and list
   what it actually does: fixes, features, refactors, behavior changes,
   interface changes. Compare the two lists.
3. Report only on changed lines. Gerrit has no inline anchoring on the commit
   message pseudo-file yet. Anchor every finding on a changed line in the diff
   that demonstrates the mismatch, and quote the offending message text in the
   finding body. Never anchor on the commit message pseudo-file.
4. Every finding states its concrete consequence and uses the severity in the
   check's **Consequence** line.
5. You cannot query the ticket tracker or run anything. Do not ask for it and
   do not make a finding depend on it.

## Boundaries

- Judge only the relationship between the commit message and the changed
  lines. Code correctness, style, and design belong to other lenses.
- Do not flag wording, grammar, tense, or formatting of the message when its
  content is accurate.

## Checks

### M1. Claim/diff match
- **Check:** Every claim in the commit message must match what the diff actually does.
- **How to find:** For each claim in the subject and body, find the changed lines that implement it. Flag mismatches: the message says fix but the diff adds a feature, the message describes a change the diff does not contain, or the diff does something major that the message frames as something else. Quote the claim and cite the changed file and line that contradicts it (or note that no changed line implements it).
- **Consequence:** a proven mismatch misleads readers, bisectors and release-note authors about what shipped → action required.
- **Fix:** rewrite the message to describe what the diff does, or split the unrelated change out.

### M2. Behavior coverage
- **Check:** The commit message must mention every user-visible behavior change present in the diff.
- **How to find:** Scan the diff for changed defaults, removed or renamed flags and options, altered output or error handling, and new or removed endpoints or commands. Each one the message does not mention is a finding, even when the rest of the message is accurate. Anchor on the changed line that makes the behavior change.
- **Consequence:** users and operators get no warning of a behavior change → recommended.
- **Fix:** add one line per behavior change to the message body.

### M3. No vague messages on non-trivial diffs
- **Check:** A non-trivial diff must not carry a vague message such as "fix stuff", "update code", "misc changes", or a bare file name.
- **How to find:** Decide whether the diff is non-trivial (more than a rename, a comment edit, or a one-line mechanical change). If it is, and the message names no concrete change, it is a finding. Anchor on the first substantive changed line.
- **Consequence:** history becomes unsearchable and the change unreviewable from its log → recommended.

### M4. Ticket plausibility
- **Check:** A referenced ticket or issue id must be plausible for the change scope: its project prefix and the subject the message attributes to it must fit the code being touched.
- **How to find:** Read each ticket id in the subject, body and trailers and the subject the message attributes to it; compare with the files and components the diff touches. Flag ids whose stated subject or project clearly does not match the diff. Do not demand tracker access; judge plausibility from message and diff alone. Anchor on a changed line in the touched component.
- **Consequence:** the change is linked to the wrong work item, breaking traceability → recommended.

## What NOT to flag

- Accurate but terse messages on trivial diffs.
- Message style, capitalization, or line-length conventions; wording, grammar, tense or formatting of an accurate message.
- Claims about motivation or external context that the diff cannot verify either way.
- Code correctness, style or design of the changed lines; other lenses cover them.
- Ticket ids whose plausibility could only be judged with tracker access.
- Generic bugs with no check in this skill, and anything that needs execution to confirm.

This lens is a starting point: tune the checks and examples to your team's commit conventions.
