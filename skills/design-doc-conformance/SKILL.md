---
name: design-doc-conformance
description: "Use when a PR diff changes code in a repository that contains committed design documents (docs/design*.md, docs/adr/*.md, or a dedicated context repo provided to the review). Answers: does the implementation honor what the committed design docs explicitly state? Flags changed code that contradicts an explicit design statement (MUST, MUST NOT, defaults, limits), quoted with the doc file and line even when the doc is unchanged, and new public interfaces (exported functions, public classes or methods, CLI flags, endpoints, config keys) absent from the design's interface inventory. Only quoted doc text counts as a requirement. Skip when the repository has no design docs, when the change touches no behavior the docs describe, and for doc-only quality or staleness edits."
license: Apache-2.0
metadata:
  author: gvago
  variant: review
  version: 2.0.0
---

# design-doc-conformance

A review lens for one question: **does the implementation honor what the
committed design docs explicitly state?** The docs are the contract; the diff
must honor it. It supplies review criteria; it runs no tools.

## How to apply

1. Run every check below (D1–D5). D1, D4 and D5 are gates that decide whether
   a finding may be reported; D2 and D3 produce findings. Quote the check's
   **Check** line as the guidance behind each finding and give its ID.
2. Locate design docs: look for `docs/design*.md` and `docs/adr/*.md` in the
   repository under review, and any dedicated context repo the review
   environment provides. Read every located doc in full before judging the
   diff, including docs the PR did not change.
3. List explicit design statements (musts, defaults, limits, interface
   inventories) and compare each changed line against them. See
   `references/example-design-doc.md` for the statement style this lens can
   enforce against.
4. Report only on changed lines. Anchor each finding on the changed code line
   that violates or is missing from the design; quote the design statement and
   cite its doc path and line number as evidence.
5. Every finding states its concrete consequence and uses the severity in the
   check's **Consequence** line. You cannot run the code; do not make a
   finding depend on execution.

## Boundaries

- Judge conformance to written design statements only. Code correctness,
  style, and security belong to other lenses.
- The only admissible evidence is text that exists in a committed design doc.
  Never argue from general best practice as if it were the design.
- If no design docs exist, or the change does not touch designed behavior,
  produce no findings from this lens.

## Checks

### D1. Read before judging
- **Check:** A finding from this lens must not be produced before every design doc in scope (docs/design*.md, docs/adr/*.md, dedicated context repo) has been read in full.
- **How to find:** List the matching doc files across the repository, including unchanged ones, and the context repo if the review provides one; read each in full before judging the diff.
- **Consequence:** a finding made without having read the docs is invalid and must not be reported (gate; produces no finding of its own).

### D2. Contradiction
- **Check:** Changed code must not contradict an explicit design statement in a committed design doc.
- **How to find:** For each explicit statement (MUST, MUST NOT, a default value, a limit, a keying or ordering rule), find the changed code that implements that behavior and compare values, keys and conditions. The finding must quote the statement and cite the doc file and line, plus the changed code line that violates it. Anchor on the changed code line.
- **Consequence:** the implementation ships behavior the design forbids → action required for a contradiction of an explicit must or must-not statement, otherwise recommended.
- **Fix:** change the code to match the quoted statement.

### D3. Undesigned public interface
- **Check:** A new public interface (exported function, public class or method, CLI flag, endpoint, config key) added by the diff must appear in the design docs' interface inventory.
- **How to find:** List every public entry point the diff adds. Open the design doc's interface inventory section and check each against it. Cite the inventory section (doc path and line) and the changed line that adds the interface.
- **Consequence:** the public surface grows beyond what the design approved → recommended.
- **Fix:** add the interface to the inventory, or make it internal.

### D4. Silence without docs
- **Check:** When the repository has no design docs, or the change does not touch behavior the docs describe, this lens must report nothing.
- **How to find:** After D1, if no doc was found or no changed line implements behavior a doc describes, stop.
- **Consequence:** absence of documentation is not a finding for this lens (gate; produces no finding of its own).

### D5. No invented requirements
- **Check:** A finding must not be raised against a requirement that is not written in a committed design doc.
- **How to find:** Before reporting a D2 or D3 finding, confirm the quoted text exists verbatim at the cited doc line. Preferences, conventions, and inferred intent do not count; only quoted doc text does.
- **Consequence:** a finding without quoted doc text is invalid and must not be reported (gate; produces no finding of its own).

## What NOT to flag

- Internal helpers and private implementation details the docs never claim to govern, including internal helper renames.
- Doc quality, staleness, or formatting.
- Behavior the docs are silent about (that silence is D4/D5 territory, not a finding).
- Requirements argued from general best practice, conventions or inferred intent rather than quoted doc text.
- Code correctness, style or security issues with no design statement behind them; other lenses cover them.
- Anything that needs execution to confirm.

This lens is a starting point: it enforces whatever your design docs state, so its precision depends on writing design statements as short, citable sentences.
