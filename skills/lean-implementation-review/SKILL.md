---
name: lean-implementation-review
description: "Use when a PR diff adds or changes application logic: request handlers, services, data access, feature-flag or HTTP client calls, error handling, new helpers or classes, or a fix or speed-up applied to existing code, in any language. Answers one review question for the changed code: could this change have been done cheaper, simpler or more completely? Flags the same DB, flag or HTTP read repeated within one request (including inside helpers the change calls), several calls where a batch call exists, a second query that only re-fetches rows a first query found, one read per item in a loop, a fix or speed-up applied to one path while a sibling keeps the old code, error handling that branches on error message text, logic the repository, standard library or an installed dependency already provides, and code that adds structure without need (unused options, one-use abstractions, near-duplicate blocks). Findings are efficiency and maintainability findings, reported even when behaviour is correct. Skip docs-only, test-only, formatting-only and generated-code diffs."
license: Apache-2.0
metadata:
  author: gvago
  inspired_by: "ponytail review checklist, https://github.com/DietrichGebert/ponytail (MIT); concepts only, own words"
  variant: review
  version: 5.0.0
---

# Lean implementation review

A review lens for one question about the changed code: **could this change have
been done cheaper, simpler, or more completely?** It finds work the code does
not need to do and code the change did not need to add. The code can be fully
correct and still have these findings; report them anyway. It supplies review
criteria; it does not provision tools or claim execution.

## How to apply

1. Run every check below (L1–L10) against the changed code, whatever the
   language. Each check says what to look for and how to find it; quote the
   check's **Check** line as the driving guidance in your finding.
2. Read beyond the hunk. Most findings here are invisible in one hunk: follow
   each changed entry point into every helper and service it calls, including
   files the PR did not change, and read the shared utility modules.
3. Anchor every finding on a line the PR changed. When the evidence lives in an
   unchanged file (a helper that repeats a read, a sibling that kept the old
   code, an existing utility), cite that file as evidence and name it in the
   description.
4. Every finding needs a concrete cost: which request makes which extra calls,
   which path is still slow, which wording change would break the branch, which
   lines could be deleted.
5. Give the smallest fix: pass a value down, call the batch method, use the
   existing helper or standard function, inline or delete the code. Never
   propose new layers, frameworks or config.
6. Report one finding per check and location. Do not fold findings from
   different checks into one (for example a one-use class and the helper it
   re-implements are two findings, L9 and L7). Teams adopt this lens to see
   every lean-code issue, so `informational` findings are wanted: report them
   whenever the check applies, even when the change has several higher-impact
   findings.

## Checks

### L1. Same read twice in one request
- **Check:** One request must not run the same DB query, repository call, feature-flag lookup or outbound HTTP call (same target, same arguments) more than once.
- **How to find:** For each changed entry point (route handler, controller, job step), list every read on its path, including reads inside the helpers and services it calls; open them even when unchanged. Duplicates with the same arguments are findings. Name both call sites.
- **Consequence:** one extra round-trip per request for every caller → `remediation_recommended`; inside a per-item loop → L4.

### L2. Several calls where one batch call exists
- **Check:** When the client or repository offers a batch or multi-key method, the change must not make separate calls for keys it already knows together.
- **How to find:** Collect calls to the same client with different keys (several flags, several IDs) in one entry point. Search the client or repository module for a batch method (names like `get_flags`, `getFlags`, `find_by_ids`, `findByIds`, `get_many`, `batch`, `in_bulk`).
- **Consequence:** N round-trips instead of 1 → `remediation_recommended`.

### L3. A second query that only re-fetches what the first query found
- **Check:** The change must not run a query for IDs and then a second query that loads the rows for exactly those IDs, when one query with the first query's filter returns the same rows.
- **How to find:** For every changed function, look for a call that returns IDs (often named `*_ids`, `list*Ids`, `select id`) whose result is passed straight into a by-IDs lookup (`find_by_ids`, `findByIds`, `WHERE id IN`/`ANY`). Open the first query: if its filter (owner, manager, parent, status) could select the full rows directly, it is a finding. Report each place the pair occurs. Also flag the pair when the change introduces it as a "batching" speed-up: two round-trips where one would do.
- **Consequence:** two round-trips per request where one would do, and two queries to keep in step → `remediation_recommended`.

### L4. One read per item
- **Check:** A loop must not issue one DB, flag or HTTP call per item when a batch method or a single filtered query can fetch them all.
- **How to find:** Look for a read call inside any loop or comprehension over a list on a request path (`for`, `while`, `forEach`, `map`, list/dict comprehensions, `asyncio.gather` over per-item reads).
- **Consequence:** cost grows with list size → `action_required` on a hot path, else `remediation_recommended`.

### L5. Fix or speed-up applied to one path only
- **Check:** When a change fixes or speeds up a pattern in one place, every other place with the same pattern must get the same change, or the shared code must be fixed once.
- **How to find:** Name the pattern the change removes (a per-item loop, a missing guard, a slow query, a copied block). Grep the repository for the same pattern: sibling handlers, near-copies, other callers of the same function. Each unchanged copy is evidence. Anchor the finding on the changed line that applied the fix, and name every unchanged copy with file and line.
- **Consequence:** the old cost or bug stays on the other paths → rate by what the unchanged copy still does; a copy without a defect is `remediation_recommended`.

### L6. Error handling that matches message text
- **Check:** Control flow must not depend on error message text, and new code must not raise a plain error with a message that callers then match by text.
- **How to find:** In changed `catch`/`except` blocks and conditions, look for comparisons on `message`, `str(e)`, `String(err)`, `e.args`, `repr(e)`, `getMessage()`, with `==`, `in`, `includes`, `startswith`, `startsWith`, `contains` or a regex. Open the error classes the repository defines and name the typed field or class to check instead (status code, error code, service name, exception type).
- **Consequence:** a wording change silently changes behaviour → `remediation_recommended`.

### L7. Code the repository already has
- **Check:** New code must not re-implement a helper the repository already exports.
- **How to find:** For every new loop, local helper or inline transformation (grouping, chunking, summing by key, deduplicating, mapping by key, retrying, formatting), list the repository's shared modules (`utils`, `lib`, `shared`, `common`, `helpers`, `core`) and read their exports; name the matching helper with its path.
- **Consequence:** two copies to keep in sync → `informational`.

### L8. Code the standard library or an installed dependency already does
- **Check:** New code must not hand-write what the language's standard library or an already-installed dependency does in one call.
- **How to find:** For every new hand-written loop or helper, ask whether a built-in does the same job: finding a max/min by key, summing, counting, grouping, sorting, deduplicating while keeping order, joining, date arithmetic, parsing. Typical replacements: `max(..., key=..., default=None)`, `sum(...)`, `collections.Counter`, `dict.fromkeys`, `itertools`, `Array.prototype.reduce`/`Math.max`, `Object.groupBy`, `Set`. Check the dependency manifest before suggesting a library; never suggest adding one.
- **Consequence:** more code to read and test than the one-line built-in → `informational`.

### L9. Structure without need
- **Check:** New code must not add parameters, options, flags, classes, wrappers or layers that nothing needs: a parameter no caller passes and the body never reads, a class with one method used once, a wrapper that only forwards its arguments, an interface with one implementation.
- **How to find:** For each new parameter, check every caller and the body. For each new class, interface or wrapper, count its uses and the state it holds; one use and no state means a plain function or inline code would do. Also check for functions the change leaves without any caller.
- **Consequence:** an interface that promises behaviour that does not exist, or indirection every reader must follow → `informational`.

### L10. Near-duplicate blocks
- **Check:** The change must not add a block that copies an existing block with small edits when both must change together.
- **How to find:** For each new block of more than a few lines, and each new computation of a value (a total, a status count, a formatted record), search the changed files and the repository for code that computes the same value or has the same shape (same calls in the same order, same query with one field changed, the same sums written differently). A new function that recomputes what another new or existing function already computes counts. Name the copy with file and line.
- **Consequence:** fixes applied to one copy miss the other (see L5) → `remediation_recommended` when the copies carry logic, else `informational`.

## What NOT to flag

- Reads repeated on purpose: a re-read after a write, optimistic locking, polling, retries.
- Calls with different arguments or different targets.
- Repeats across different requests, jobs or processes; L1 is about one request.
- A value the client already caches per request; check the client before flagging.
- Matching on a documented error code or status field, or on text from a third-party API that offers no code (say so instead).
- Sibling paths that already have the fix, or that a shared middleware or scoped query covers.
- A built-in replacement that changes behaviour (rounding mode, ordering, stability, error on empty input); only suggest exact equivalents.
- Small, readable code where the replacement is not clearly shorter or clearer.
- Style, naming, or "consider" suggestions without a concrete cost.
- Code marked with a `shortcut:` comment that names its limit, unless the stated load already crosses it.

Rule concepts written in our own words, inspired by the review checklist of [ponytail](https://github.com/DietrichGebert/ponytail) (MIT). No text is reproduced. Apache-2.0.
