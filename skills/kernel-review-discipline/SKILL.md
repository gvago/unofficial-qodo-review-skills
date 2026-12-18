---
name: kernel-review-discipline
description: "Use when a PR diff changes Linux kernel code and the review has candidate findings from any kernel lens (intent, execution flow, lifecycle, locking, security, driver, subsystem guide); apply it last, to every candidate. Answers: is this kernel finding proven against the code, new in this patch, specific, and at the right severity? Flags candidates with no concrete triggering path, candidates dismissed only by assuming callers or legacy code mask the defect, duplicates of one root cause, pre-existing low/medium issues, findings missing file, function or trigger, and severity that ignores consequence or lowers a level for believed unreachability; uses callers and guards in unchanged files as proof. Skip for non-kernel diffs and when no kernel lens produced a candidate. Part of the linux-kernel-review suite."
license: Apache-2.0
metadata:
  author: Sashiko contributors / Chris Mason
  adapted_by: gvago
  source: https://github.com/sashiko-dev/sashiko (Apache-2.0), references from masoncl/review-prompts (MIT)
  variant: review
  version: 2.0.0
---

# kernel-review-discipline

The gate every candidate kernel finding must pass, applied last: **is the
finding proven against the code, introduced by this patch, specific, and at
the right severity?** It supplies review criteria; it does not run tools.

## How to apply

1. Collect every candidate from the other kernel lenses. Run every check below
   (D1–D7) on each, in order. Quote the check's **Check** line when it decides
   whether a finding is kept, merged, re-scoped or re-leveled, and give its ID.
2. Read beyond the hunk to prove or disprove: open callers, guards, lock
   owners and teardown paths, including unchanged files. Full proof protocol:
   `references/false-positive-guide.md`; level definitions:
   `references/severity.md`.
3. Report only on changed lines. Evidence from unchanged files is cited by
   file and line, anchored on the changed line that depends on it.
4. You cannot build, boot or run tests. "Could not confirm by running it" is
   never a reason to drop or keep a finding.

## Checks

### D1. Proven with concrete evidence
- **Check:** A finding must be proven with concrete evidence from the code; for deadlocks, infinite waits, crashes and corruption, the evidence is that the path is structurally possible, not that it fires on every run.
- **How to find:** Write the triggering path for the candidate (entry → changed line → failure) using only code you have read. Do not dismiss a structurally possible deadlock, crash or corruption as "unlikely in practice".
- **Consequence:** an unproven finding is noise → drop it, or keep it as speculative under D6; a proven one keeps its lens severity.

### D2. Duplicates merged, specifics kept
- **Check:** Candidates sharing a root cause or line must be merged into one finding that keeps the most specific details, never generalized into a vague category.
- **How to find:** Group candidates by the line and by the root cause (the same missing cancel, the same unchecked return). Merge complementary reasoning from different lenses and keep each lens's check ID.
- **Consequence:** duplicates double-count one bug; generalized findings lose the fix → informational (process).

### D3. Conflicts re-verified; local defects not explained away
- **Check:** When one lens raised a concern and another dismissed it, the concern must be re-verified and discarded only when the dismissal's evidence concretely disproves it, and a defect in the patch's own code must not be discarded by assuming callers, parallel code or legacy layers mask it.
- **How to find:** Treat both views as hypotheses. To discard on "the caller prevents this", open that caller (unchanged files included) and cite the specific code that makes the failure structurally impossible. If you cannot cite it, keep the finding.
- **Consequence:** a real defect dropped on an assumption → the finding stands at its lens severity.

### D4. False-positive check passed
- **Check:** A finding may be discarded as a false positive only with concrete proof that invalidates its reasoning; inability to confirm is not grounds to drop it.
- **How to find:** Run each survivor through `references/false-positive-guide.md`, following every section and completing task POSITIVE.1. Common traps it covers: defensive-programming requests, comment-based dismissals, locking already held by a caller, lifecycle serialization, intentional backwards compatibility, test code, reverts.
- **Consequence:** false positives erode trust; dropped true positives miss bugs → apply before reporting.

### D5. Pre-existing issues filtered
- **Check:** A bug that predates the patch must be labelled pre-existing and reported only at high or critical severity.
- **How to find:** Read the unchanged code before the hunk and the removed lines. If the defect was there before and the patch neither introduces nor widens it, it is pre-existing.
- **Consequence:** pre-existing low/medium issues are not the patch's responsibility → do not report; high/critical → report and say it predates the patch.

### D6. Severity calibrated from consequence
- **Check:** Severity must be set by reasoning consequence → triggering path → reachability, stated at the start of the explanation; untrusted, remote or unprivileged reachability raises the level, believed unreachability never lowers it, and a speculative finding is capped at Medium but still reported.
- **How to find:** Use `references/severity.md`. Critical: data loss, memory corruption, security vulnerability, oops triggerable from userspace or remotely, ABI break without deprecation. High: panic or oops, logic error with wrong functional behaviour, resource or lock leak, core locking violation. Medium: cold-path leaks, inefficient locking, wrong statistics, meaningful code/commit-message mismatch, kselftest and userspace-tool issues. Low: naming, style, comment typos, build-only issues.
- **Consequence:** Critical/High → action required; Medium → recommended; Low → informational (usually do not report). Speculative is the only reason a level goes down.

### D7. Specific: file, function, line, trigger
- **Check:** Every finding must cite exact function name(s), file path(s), line numbers when known, and the triggering condition, and must not invent line numbers.
- **How to find:** Replace "potential overflow in ring buffer calculations" with which variable overflows, in which function, under what input. Use the nearest verified symbol when the line is unknown.
- **Consequence:** an unspecific finding cannot be verified or fixed → rewrite it, or drop it if it cannot be made specific.

## What NOT to flag

- Style, naming, formatting, typos in comments (checkpatch territory).
- Defensive checks you cannot prove are reachable with bad data.
- Ignored returns from calls that cannot fail, from debugfs APIs, or on teardown paths.
- Pre-existing low/medium issues not introduced by this patch.
- Removal of assertions/WARN/BUG as a regression.
- Leaks in kselftests or short-lived userspace test programs unless they can crash the system.
- Races already closed by a lock or barrier you can cite; theoretical races with no constructible interleaving.
- Findings with no check ID from a kernel lens; anything that needs a build, boot or test run to confirm.

## References (load only when needed)

- references/false-positive-guide.md, the full proof protocol (495 lines).
- references/severity.md, level definitions, calibration questions.

## Sourcing

Stage text adapted from Sashiko (Apache-2.0). References reproduced from
masoncl/review-prompts (MIT).
