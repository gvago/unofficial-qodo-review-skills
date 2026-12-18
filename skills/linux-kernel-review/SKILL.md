---
name: linux-kernel-review
description: "Use when a PR diff modifies Linux kernel code (C or Rust in a kernel tree: drivers/, fs/, mm/, net/, kernel/, block/, io_uring/, include/linux/, arch/). Answers: which kernel lenses apply to this change, and is every finding proven against the code, scoped to changed lines and given the right severity? Flags findings that rest on an unproven assumption, that sit on unchanged code without a changed-line anchor, that lack a file, function and triggering condition, or whose severity does not follow kernel consequence (memory corruption, UAPI break, deadlock vs cold-path leak). Uses callers, lock owners and teardown paths in unchanged files as evidence. Skip for non-kernel diffs, userspace-only tooling outside a kernel tree, and documentation-only changes. Part of the linux-kernel-review suite."
license: Apache-2.0
metadata:
  author: Sashiko contributors / Chris Mason
  adapted_by: gvago
  source: https://github.com/sashiko-dev/sashiko (Apache-2.0), references from masoncl/review-prompts (MIT)
  variant: review
  version: 2.0.0
---

# linux-kernel-review

Routes a Linux kernel diff to the kernel review lenses and holds the contract
every kernel finding must meet: **which lenses apply, and is each finding
proven, anchored and calibrated?** It supplies review criteria; it does not
run tools. It is a starting point to tune against your own kernel tree.

## How to apply

1. Run every check below (K1–K6) on the review as a whole. Quote the check's
   **Check** line and give its ID when a finding is shaped by it.
2. Read beyond the hunk: open the callers of each changed function, the
   owners of the locks it takes, its error and teardown paths, and the
   structures it publishes, including unchanged files.
3. Report only on changed lines. When the evidence lives in an unchanged file
   (a caller that holds a lock, a remove path that frees the object), anchor
   the finding on the changed line that depends on it and cite the unchanged
   file and line.
4. You cannot build, boot, run kselftests or trace the kernel. Reason
   statically; do not ask for execution and do not make a finding depend on it.
5. Every finding names the lens check ID it comes from (for example `L4`,
   `C1`, `S2`).

## Lens routing

Apply every lens whose scope the diff touches. A patch can match several.

| Lens skill | Scope |
|---|---|
| kernel-change-intent | Goal, architecture, UAPI, claim-vs-code verification |
| kernel-execution-flow | Control flow, error paths, NULL derefs, off-by-one |
| kernel-resource-lifecycle | Leaks, UAF, double free, refcounts, async teardown |
| kernel-locking-concurrency | Deadlocks, atomic-context sleeps, RCU, races |
| kernel-security-audit | OOB, integer overflow, TOCTOU, info leaks |
| kernel-driver-hardware | Registers, DMA, barriers, IRQ, suspend/resume |
| kernel-subsystem-guides | Per-subsystem invariants, loaded by trigger table |
| kernel-review-discipline | False-positive gate, severity, specificity; applied last |

Dedup and report rendering are handled by the review platform; their
reasoning rules live in kernel-review-discipline.

## Checks

### K1. Route through every matching lens, guides first
- **Check:** A kernel diff must be checked against kernel-subsystem-guides first, then every lens whose scope it touches, and every candidate must pass kernel-review-discipline before it is reported.
- **How to find:** List the changed paths and the kernel APIs the changed lines call (`kzalloc`, `spin_lock`, `call_rcu`, `copy_from_user`, `dma_map_*`, `request_irq`, `INIT_WORK`, ...). Match them against the routing table above and the trigger table in kernel-subsystem-guides; open every matching guide before analysis.
- **Consequence:** a lens that is skipped leaves its class of defect unchecked; a candidate that skips the gate adds noise → informational (process).

### K2. Prove every claim against the code
- **Check:** A finding must be proven against the code, and the patch, its commit message and its comments must be assumed possibly wrong until verified.
- **How to find:** For each candidate, trace the concrete path in the source (caller → changed line → effect). Read the commit message and check each claim against the diff. For deadlocks, infinite waits, crashes and corruption, show the path is structurally possible; it need not fire on every run.
- **Consequence:** unproven findings are noise and erode trust in the suite; proven ones carry the lens severity → see the lens check.

### K3. Changed lines only, with cross-file anchors
- **Check:** Findings must sit on lines the patch changed, with evidence from unchanged files cited by file and line.
- **How to find:** Judge the changed lines plus the context needed to prove or disprove a concern. When the defect is in unchanged code that the change now reaches, anchor on the changed call or assignment and cite the unchanged location.
- **Consequence:** findings on untouched code are not actionable for this patch → do not report; pre-existing issues follow K6.

### K4. Severity follows kernel consequence
- **Check:** Severity must follow the kernel consequence: proven memory corruption, use-after-free, UAPI/ABI break, deadlock, sleep in atomic context or security defect is action required; a weaker, cold-path or speculative case is recommended; a note is informational.
- **How to find:** Reason consequence → triggering path → reachability (details in kernel-review-discipline D6). Untrusted, remote or unprivileged reachability raises the level; believed unreachability never lowers it.
- **Consequence:** wrong severity buries real bugs or inflates noise → recommended.

### K5. Cite file, function and trigger
- **Check:** Every finding must cite the file, function, exact line when known, the triggering condition, and the lens check ID, and must not invent line numbers.
- **How to find:** Use the nearest verified symbol when the line is unknown. Classify each finding as security, correctness or maintainability.
- **Consequence:** vague findings ("potential overflow in ring code") cannot be verified or fixed → recommended.

### K6. Few proven, high-value findings
- **Check:** The review must report a few proven, high-value findings rather than many speculative ones, and pre-existing issues only when high or critical.
- **How to find:** After the lenses, drop duplicates sharing a root cause, keep the most specific version, and check whether each bug predates the patch (read the unchanged code before the hunk).
- **Consequence:** noise is the main failure mode of kernel review → recommended.

## What NOT to flag

- Style, naming, formatting, typos in comments (checkpatch territory).
- Defensive checks you cannot prove are reachable with bad data.
- Ignored returns from calls that cannot fail, or from debugfs APIs.
- Pre-existing low/medium issues not introduced by this patch.
- Removal of assertions/WARN/BUG as a regression.
- Findings with no check ID from a kernel lens; generic remarks belong to the general review.
- Anything that needs a build, boot or test run to confirm.

## Sourcing

Protocol derived from Sashiko (Apache-2.0, sashiko-dev/sashiko) and Chris
Mason's review-prompts (MIT, masoncl/review-prompts). Reference files under
the lens skills reproduce masoncl content under its MIT license.
