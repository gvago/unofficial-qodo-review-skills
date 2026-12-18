---
name: kernel-execution-flow
description: "Use when a PR diff changes control flow in Linux kernel C or Rust code: branches, loops, switch, goto error labels, return-value handling, pointer dereferences, #ifdef/CONFIG_ blocks or static/inline/section placement. Answers: does every path through the changed code, including its error paths, behave correctly? Flags inverted or off-by-one conditions, unchecked returns of allocation, init, locking and resource calls, NULL (or ERR_PTR) dereferences that a traced path can reach, values used uninitialized or after they went stale, and CONFIG_ misspellings or #ifdef/linkage breaks. Traces into callees and callers in unchanged files to prove the path. Skip for diffs that only change data tables, comments or documentation. Part of the linux-kernel-review suite."
license: Apache-2.0
metadata:
  author: Sashiko contributors / Chris Mason
  adapted_by: gvago
  source: https://github.com/sashiko-dev/sashiko (Apache-2.0), references from masoncl/review-prompts (MIT)
  variant: review
  version: 2.0.0
---

# kernel-execution-flow

A review lens for one question about changed kernel code: **does every path
through it, including every error path, behave correctly?** It traces C (or
Rust) execution statically; it does not run tools.

## How to apply

1. Run every check below (F1–F5) against the changed code. Quote the check's
   **Check** line as the guidance behind each finding and give its ID.
2. Trace every branch, switch, loop and goto in the changed code, and every
   error-handling path (`goto err_*;`). Never infer behaviour from return
   types, comments, WARN_ON/BUG_ON or error-handling patterns; trace the
   concrete path. Full tracing discipline: `references/technical-patterns.md`.
3. Read beyond the hunk: open each callee to learn what it can return (NULL,
   `ERR_PTR`, negative errno) and each caller to learn what it passes in,
   including unchanged files.
4. Report only on changed lines. When the failing callee or caller is
   unchanged, anchor on the changed line that calls it or uses its result and
   cite the unchanged file and line.
5. For deadlock, infinite-wait or crash candidates, prove the path is
   structurally possible, not that it fires every run (method:
   `references/callstack.md`). A concern you can state only speculatively is
   reported at most as recommended. You cannot build, boot or run tests.

## Checks

### F1. Logic error in a condition or bound
- **Check:** Changed loop conditions, comparisons, bounds and expressions must not be inverted, off by one, or wrong through operator precedence.
- **How to find:** For each changed condition, evaluate it at the boundary values (0, 1, size−1, size, max). Check `<` vs `<=` against the array or buffer size, `!` placement, `&&`/`||` grouping, and shifts or masks mixed with comparisons without parentheses.
- **Consequence:** wrong result, skipped element or out-of-range access → action required when proven on a real path; recommended when the consequence is contained.

### F2. Unhandled error path or unchecked return
- **Check:** Returns of allocation, init, locking and resource-management calls must be checked, and every error path must undo exactly what succeeded before it.
- **How to find:** For each changed call to `k*alloc`, `*_init`, `*_register`, `request_*`, `*_get`, `mutex_lock_interruptible`, `dma_map_*` and similar, check the return is tested. For each `goto` label, list what was acquired before each jump and compare with what the label releases. Exceptions: `__init`/early-boot code, debugfs APIs, teardown paths, explicit `(void)` casts with sound justification.
- **Consequence:** NULL dereference, leak or half-initialized state on failure → action required on a real path; recommended when contained.

### F3. Reachable NULL or ERR_PTR dereference
- **Check:** A pointer must not be dereferenced on a path where a traced caller or callee can make it NULL or an `ERR_PTR`.
- **How to find:** For each changed dereference (`->`, `*p`, array index on a pointer), trace where the pointer comes from. Open the producer (unchanged files included) and note whether it returns NULL or `ERR_PTR`, and whether the check uses the matching test (`IS_ERR` vs `!p`). Reading a pointer field is not a dereference; only accessing its contents is. Prove the NULL can reach the access.
- **Consequence:** kernel oops → action required.

### F4. Preprocessor or linkage break
- **Check:** Config tests must name real `CONFIG_` symbols, `#ifdef` branches must stay consistent, and `static`/`inline`/section placement must not break linking or lose symbols under LTO.
- **How to find:** Grep changed lines for `#if`, `#ifdef`, `IS_ENABLED(`, `IS_REACHABLE(`; check each symbol exists in a `Kconfig` (`config FOO`) and carries the `CONFIG_` prefix (not `HAVE_` where `CONFIG_` was meant). Compare function signatures and declarations in both branches. Check `__init`/`__exit` code referenced from non-init code and `static` functions referenced across files.
- **Consequence:** code silently compiled out, build or link failure in some configs, or a section mismatch → recommended; action required when a security or correctness path is compiled out.

### F5. Value used uninitialized or after it went stale
- **Check:** A changed path must not read a variable or field before every path assigns it, or use a value cached before a call or unlock that can change it.
- **How to find:** For each local used after a branch or `switch`, check every path assigns it (including `default:` and early `goto`). For each value copied from shared state, check whether a call between the copy and the use can drop a lock, sleep or modify the source. Compiler-provable initialization is not a finding (see What NOT to flag).
- **Consequence:** wrong value used in a decision or written to hardware or userspace → action required when proven; recommended otherwise.

## What NOT to flag

- Errors impossible in the call path found (e.g. guarded by IS_ENABLED upstream). Prove reachability before reporting.
- Defensive bounds checks without a proven untrusted source.
- likely()/unlikely() hint changes with no logic impact.
- Ignored returns from calls that cannot fail, from debugfs APIs, or on teardown paths that must proceed regardless.
- "Uninitialized" variables that every path assigns before use, or that the callee always writes.
- Removal of WARN_ON/BUG_ON or assertions, on its own.
- Pre-existing low/medium issues the patch did not introduce, and concerns you cannot prove against the code.
- Style and checkpatch remarks; anything that needs a build or test run to confirm.

## References (load only when needed)

- references/technical-patterns.md, core kernel tracing rules, context
  rules, error-handling notes, RCU mandatory check.
- references/callstack.md, blocking/waiting bug analysis protocol.

## Sourcing

Stage text adapted from Sashiko (Apache-2.0). References reproduced from
masoncl/review-prompts (MIT).
