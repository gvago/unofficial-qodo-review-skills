---
name: kernel-change-intent
description: "Use when a PR diff changes Linux kernel code and carries a commit message, or changes UAPI headers (include/uapi/), ioctl/sysfs/netlink interfaces, ops structures or shared kernel structs. Answers: does the code do what the commit message claims, without breaking userspace ABI or leaving callers, initializers or callbacks behind? Flags commit-message claims the diff does not implement, UAPI/ABI changes without deprecation, a core or struct change whose callers and initializers in unchanged files were not updated, ops structures missing required callbacks, and invalid arguments passed to kobject, netdev and similar subsystems. Skip for diffs with no behavioural change (comments, formatting) and for low-level memory or locking defects (other kernel lenses). Part of the linux-kernel-review suite."
license: Apache-2.0
metadata:
  author: Sashiko contributors / Chris Mason
  adapted_by: gvago
  source: https://github.com/sashiko-dev/sashiko (Apache-2.0), references from masoncl/review-prompts (MIT)
  variant: review
  version: 2.0.0
---

# kernel-change-intent

A review lens for one question about a kernel patch: **is the change sound,
does it keep userspace ABI, and does the code do everything the commit
message claims?** It supplies review criteria; it does not run tools.

## How to apply

1. Run every check below (I1–I5) against the changed code. Quote the check's
   **Check** line as the guidance behind each finding and give its ID.
2. Read the commit message first, then verify every claim against the diff.
   Do not trust the message; it may be wrong or misleading.
3. Read beyond the hunk: grep the tree for callers of every changed function,
   initializers of every changed struct, and every implementation of a changed
   ops structure, including unchanged files.
4. Report only on changed lines. When the evidence is an unchanged caller or
   initializer that was not updated, anchor the finding on the changed
   definition and cite the unchanged file and line.
5. Prove each finding against the code. A concern you can state only
   speculatively is reported at most as recommended. You cannot build, boot
   or run tests; do not ask for it.

## Checks

### I1. Architecturally unsound change
- **Check:** A change must not introduce a fundamentally flawed concept, a long-term maintainability hazard, or a violation of established kernel design principles.
- **How to find:** State the goal from the commit message. Consider a simpler alternative design and the system-wide implications (other users of the changed API, other architectures, configs that compile the code differently). Name the principle or existing mechanism the change bypasses.
- **Consequence:** design debt that later patches must undo → recommended.

### I2. UAPI or ABI break
- **Check:** A change must not alter UAPI or ABI (`include/uapi/` structs, ioctl numbers and layouts, sysfs/procfs/netlink attributes, syscall semantics) without a proper deprecation.
- **How to find:** Grep the diff for `include/uapi/`, `_IOR`/`_IOW`/`_IOWR`, `SYSCALL_DEFINE`, `DEVICE_ATTR`, `nla_policy`, netlink spec files. Compare old and new struct layout (field order, size, padding), attribute names and returned values.
- **Consequence:** existing userspace breaks on upgrade → action required (critical class).

### I3. Commit message claim not realized in the code
- **Check:** Every claim in the commit message must be fully realized in the diff: a core change must update its callers, a struct change must update all initializers, and side effects must be stated.
- **How to find:** List each claim ("fixes X", "converts all users", "adds Y to every driver"). For each, find the code that implements it. Grep for remaining callers of a changed signature and for `struct <name> ... = {` initializers of a changed struct, including unchanged files. Look for behaviour the diff changes that the message does not mention.
- **Consequence:** an incomplete conversion or an unstated behaviour change → action required when it changes behaviour; otherwise recommended.

### I4. Ops structure missing a required callback
- **Check:** When a structure of function pointers is defined or modified, every logically required callback must be implemented.
- **How to find:** For each changed `struct *_ops` / `*_operations` instance, open the subsystem's definition and its core code that calls the pointers; note which are called without a NULL check. Compare with sibling drivers' instances of the same ops type.
- **Consequence:** NULL function-pointer call or missing behaviour when the core invokes the callback → action required when the core calls it unconditionally; otherwise recommended.

### I5. Semantically invalid arguments to another subsystem
- **Check:** Arguments passed to external subsystems (kobjects, netdevs, sysfs, printk-style formatters, allocators) must be valid: non-empty strings, correct sizes, correct format specifiers, correct bitwise operations and sound bounds math.
- **How to find:** For each changed call into another subsystem, open the callee's contract (kernel-doc or implementation) and compare each argument: name strings, `sizeof` of the right object, `%`-specifier vs type, `|` vs `&`, flag masks, length arithmetic.
- **Consequence:** registration failure, wrong behaviour or corrupted output → recommended; action required when it corrupts memory or state.

## What NOT to flag

- Low-level memory or locking errors, other lenses own those.
- Stylistic disagreement with a design that violates no kernel principle.
- Commit message wording nits with no code impact.
- Intentional backwards-compatibility code kept for old userspace.
- Concerns you cannot prove against the code; inability to confirm a design worry is not a finding.
- Pre-existing low/medium issues the patch did not introduce.
- Style, naming and checkpatch remarks; anything that needs a build or test run to confirm.

## Sourcing

Stage text adapted from Sashiko (Apache-2.0). No reference files needed;
this lens is pure reasoning.
