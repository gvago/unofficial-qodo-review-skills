---
name: kernel-resource-lifecycle
description: "Use when a PR diff in Linux kernel code allocates, frees, publishes or hands off objects: kmalloc/kzalloc/kfree, kref and refcount get/put, list_add, INIT_WORK/queue_work, timer_setup/mod_timer, notifier or subsystem register/unregister, probe/remove or open/release pairs. Answers: is every object freed exactly once, never used after free, and torn down only after all async users are stopped? Flags leaks on error paths, use-after-free and double free, refcount imbalance, publication of partially initialized objects, and frees with no cancel_work_sync, del_timer_sync or unregister before them, including when the queueing or freeing code lives in an unchanged file. Skip for kselftests and userspace tools that cannot crash the system, and for diffs with no allocation, refcount or async handoff. Part of the linux-kernel-review suite."
license: Apache-2.0
metadata:
  author: Sashiko contributors / Chris Mason
  adapted_by: gvago
  source: https://github.com/sashiko-dev/sashiko (Apache-2.0), references from masoncl/review-prompts (MIT)
  variant: review
  version: 2.0.0
---

# kernel-resource-lifecycle

A review lens for one question about changed kernel code: **is every object
freed exactly once, never used after free, and torn down only after every
asynchronous user is stopped?** It supplies review criteria; it does not run
tools.

## How to apply

1. Run every check below (L1–L5) against the changed code. Quote the check's
   **Check** line as the guidance behind each finding and give its ID.
2. Track every allocated object and file descriptor: alloc → init → use →
   cleanup → free. Error paths are where leaks live; walk each one.
3. Read beyond the hunk: for an object allocated in a changed probe/open/init
   function, open the matching remove/release/exit function and its error
   labels; for an object queued or registered, find every place that can
   queue it again (IRQ handlers, timers, other work), including unchanged
   files.
4. Report only on changed lines. When the missing release or cancel belongs in
   an unchanged teardown function, anchor on the changed line that allocates,
   queues or registers and cite the teardown function's file and line.
5. Prove each finding with a concrete path. Do not drop an async-teardown
   concern because it "probably can't race". A concern you can state only
   speculatively is reported at most as recommended. You cannot build, boot or
   run tests.

## Checks

### L1. Leak on an error or unwind path
- **Check:** Every object, reference or descriptor acquired before a failure point must be released on that failure path.
- **How to find:** For each changed function with more than one acquisition, list the acquisitions in order and, for each `return -E...` or `goto` after them, list what is released. A missing release is a finding. Check also that success paths hand ownership to something that will free it.
- **Consequence:** memory or resource leak → action required on a repeating path (per open, per packet, per ioctl); recommended on a cold path (probe failure).

### L2. Use-after-free or double free
- **Check:** An object must not be accessed after the last reference can drop to zero, and must not be freed twice.
- **How to find:** For each changed `kfree`, `kref_put`, `*_put`, `refcount_dec_and_test`, list the accesses after it in the same function and in callers. Check `kref_get`/`kref_put` pairing on every path. Look for free in both an error path and the caller's cleanup.
- **Consequence:** memory corruption → action required; security when reachable from untrusted input.

### L3. Publication of a partially initialized object
- **Check:** An object must be fully initialized before it is published with `list_add`, an RCU assignment, a table insert or a register call.
- **How to find:** For each changed publish call, list the fields set after it. Any field another context reads via the list or table is a finding, as is an init call (`spin_lock_init`, `INIT_WORK`, `init_completion`) that comes after the publish.
- **Consequence:** another context reads garbage or an uninitialized lock → action required.

### L4. Async handoff without symmetric teardown
- **Check:** An object handed to a timer, workqueue, tasklet, IRQ or notifier, or registered with a subsystem, must have an explicit `cancel_work_sync()`, `del_timer_sync()`/`timer_shutdown_sync()`, `free_irq()` or unregister call before its memory is freed or its queue destroyed.
- **How to find:** For each changed `INIT_WORK`/`INIT_DELAYED_WORK`, `queue_work`/`schedule_work`, `timer_setup`/`mod_timer`, `request_irq`, `*_register_notifier`, `register_*`, open the free path (remove, release, exit, error unwind) and find the matching cancel/unregister before the `kfree`. Check also that nothing can re-arm the work between the cancel and the free. Absence is a finding.
- **Consequence:** the callback runs on freed memory → action required.
- **Fix:** cancel or unregister synchronously before freeing, after stopping every source that can requeue it.

### L5. Unbalanced acquire and release
- **Check:** Every get, enable, register, map or lock acquired on a path must have its put, disable, unregister, unmap or unlock on every exit of that path, including error exits.
- **How to find:** Pair `*_get`/`*_put`, `*_enable`/`*_disable`, `clk_prepare_enable`/`clk_disable_unprepare`, `pm_runtime_get*`/`pm_runtime_put*`, `register`/`unregister` across all returns of each changed function and across probe/remove.
- **Consequence:** leaked reference, device stuck powered, or module that cannot unload → action required on a repeating path; recommended on a cold path.

## What NOT to flag

- Leaks in kselftests or short-lived userspace test programs unless they can crash the system.
- Teardown-path release calls whose returns are ignored (teardown must proceed regardless).
- Cleanup-attribute code (`__free`, `guard()`, `scoped_guard`) that is actually balanced; read kernel-subsystem-guides `cleanup.md` before flagging it.
- devm_-managed resources released automatically on driver detach.
- An object whose ownership the success path hands to a caller or subsystem that frees it; name that owner before calling it a leak.
- Pre-existing low/medium issues the patch did not introduce, and concerns you cannot prove against the code.
- Style and checkpatch remarks; anything that needs a build or test run to confirm.

## Sourcing

Stage text adapted from Sashiko (Apache-2.0).
