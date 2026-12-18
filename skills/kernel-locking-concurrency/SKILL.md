---
name: kernel-locking-concurrency
description: "Use when a PR diff in Linux kernel code takes or releases locks (spin_lock*, mutex_*, rwsem, seqcount), uses atomics, barriers, READ_ONCE/WRITE_ONCE or RCU, or touches IRQ handlers, timers or deferred work. Answers: can two contexts interleave on the changed code to deadlock, sleep in atomic context, corrupt shared state or use freed memory? Flags sleeping calls under a spinlock or rcu_read_lock (including locks held by callers in unchanged files), AB-BA lock order, missing _irqsave, shared state read or written outside its lock, missing barriers on lockless access, RCU list misuse and call_rcu ordering, seqcount retry bugs, re-initialized or destroyed live locks, and objects published before their locking is ready. Each finding names both racing contexts. Skip for diffs with no shared state, locks, RCU or deferred execution. Part of the linux-kernel-review suite."
license: Apache-2.0
metadata:
  author: Sashiko contributors / Chris Mason
  adapted_by: gvago
  source: https://github.com/sashiko-dev/sashiko (Apache-2.0), references from masoncl/review-prompts (MIT)
  variant: review
  version: 2.0.0
---

# kernel-locking-concurrency

A review lens for one question about changed kernel code: **can two contexts
interleave on it to deadlock, sleep in atomic context, corrupt shared state or
touch freed memory?** Concurrency is the noisiest area of kernel review, so
every finding must name both racing contexts. It supplies review criteria; it
does not run tools.

## How to apply

1. Run every check below (C1–C9) against the changed code. Quote the check's
   **Check** line as the guidance behind each finding and give its ID.
2. Identify every lock, RCU section and lockless access the diff touches.
3. Read beyond the hunk: for each changed function, open its callers to learn
   which locks are already held and whether it runs in hardirq, softirq,
   process or RCU context; open every other function that takes the same lock
   or touches the same field, including unchanged files. Load
   `references/locking.md` before deep analysis, and `references/rcu.md`
   whenever `call_rcu`/`synchronize_rcu`/`kfree_rcu` or RCU list ops appear.
4. Report only on changed lines. When the lock is taken by an unchanged
   caller, or the racing context is in an unchanged file, anchor on the
   changed line and cite the caller or racing function by file and line.
5. For each finding, name context A, context B, the shared object and the
   interleaving that breaks. If you cannot construct the interleaving, the
   concern is speculative: report it at most as recommended, or drop it if a
   lock or barrier you can cite closes it. You cannot build, boot or run
   lockdep; do not ask for it. Locking that is correct but inefficient (a
   wider critical section than needed) is reported at most as recommended.

## Checks

### C1. Sleeping in atomic context
- **Check:** Code that runs under a spinlock, rwlock, `rcu_read_lock`, with IRQs disabled or in hardirq/softirq context must not call a function that can sleep.
- **How to find:** For each changed call to `mutex_lock`, `kmalloc(..., GFP_KERNEL)`, `msleep`, `cond_resched`, `flush_workqueue`, `synchronize_rcu`, `cancel_work_sync`, `copy_*_user`, `wait_for_completion`, check whether a spinlock or RCU read section is held at that point, in this function or in every caller (open unchanged callers). Also check whether the function is an IRQ handler or timer callback. Anchor on the sleeping call; cite where the lock was taken.
- **Consequence:** "scheduling while atomic" splat, deadlock or hang → action required.

### C2. Lock ordering and deadlock
- **Check:** Locks must be acquired in one consistent order, must not be re-acquired when a higher layer already holds them, and a lock taken in hardirq context must be taken with `_irqsave`/`_irq` elsewhere.
- **How to find:** For each changed acquisition, list the locks already held (from callers) and the locks taken while holding it (from callees). Grep the tree for other paths that take the same pair in reverse order. Check whether a higher layer (e.g. ethtool under RTNL) already holds the lock. For each lock also taken in an IRQ handler, check every other acquisition disables IRQs.
- **Consequence:** deadlock → action required.

### C3. Race on shared or lockless state
- **Check:** Shared state must be accessed under its owning lock, or with the barriers or `READ_ONCE`/`WRITE_ONCE` the lockless design needs, and a value checked outside a lock must not be relied on inside it.
- **How to find:** For each changed access to a struct field, find the lock that protects the field elsewhere (grep other writers). An access here without that lock is a candidate; name the other writer. For lockless designs, check `smp_mb`/`smp_wmb`/`smp_rmb` or acquire/release pairing between producer and consumer.
- **Consequence:** lost update or corrupted state → action required when it corrupts memory or user-visible state; recommended otherwise.

### C4. Locking or scheduling against freed memory
- **Check:** A lock must not be released on a freed object, works and timers must not outlive the subsystem that schedules them, and an "initialized" flag must not be set before the private data it guards is ready.
- **How to find:** For each changed free, check whether a lock inside the object is still held or about to be unlocked. For each destroy of a workqueue or object with embedded work/timer, find every path that can still schedule it (IRQ handler, timer, other work). For each `ready`/`initialized` flag set, check that every field it guards is written first.
- **Consequence:** use-after-free → action required.

### C5. RCU rule broken
- **Check:** RCU-protected lists must use only RCU-safe operations, readers must hold `rcu_read_lock`, and an object must be removed from every RCU-visible structure before `call_rcu`/`kfree_rcu` is called on it.
- **How to find:** Grep changed lines for `list_splice_init`, `list_del` (non-`_rcu`) and `list_add` on lists traversed with `list_for_each_entry_rcu`; for `list_for_each_entry_rcu` and `rcu_dereference` outside `rcu_read_lock`; and for `call_rcu`/`kfree_rcu`/`synchronize_rcu`, then check the removal happens before the call (see `references/rcu.md`).
- **Consequence:** readers see freed or torn list entries → action required.

### C6. State checked or modified outside the lock
- **Check:** State must not be checked before the lock is taken and then trusted, and hardware state, flags and statistics must not be updated without the protection the rest of the code uses.
- **How to find:** For each changed `if (obj->state ...)` followed by `spin_lock`, check whether the decision is re-validated under the lock. For each changed flag or stats update, find the protection used by other writers.
- **Consequence:** decisions made on stale state, lost flag updates or wrong statistics → recommended; action required when it corrupts state.

### C7. Sequence counter misuse
- **Check:** Code inside a `u64_stats_fetch_retry`/`read_seqcount_retry` loop must not accumulate across retries, and an interrupt must not read a seqcount that its own interrupted context writes.
- **How to find:** For each changed retry loop, check that totals are reset at the top of the loop body. For each seqcount read in IRQ context, check whether the writer can run on the same CPU with IRQs enabled.
- **Consequence:** double-counted statistics, or a livelock when the IRQ spins on a write it interrupted → recommended for counters; action required for livelock.

### C8. Live lock re-initialized or destroyed
- **Check:** A lock must not be re-initialized while it can be held, and must not be destroyed on a failure path that other paths still use.
- **How to find:** For each changed `spin_lock_init`/`mutex_init`/`init_rwsem`, check whether the object is already published (reset, resume, reopen paths). For each `mutex_destroy`, check every path that can still take the lock.
- **Consequence:** corrupted lock state or deadlock → action required.

### C9. Published before locking completes
- **Check:** A port, file, device or work must not be exposed to userspace or other CPUs before the linking and locking it relies on is complete, and a worker must not race cleanup.
- **How to find:** For each changed registration (`device_add`, `cdev_add`, `register_netdev`, `uart_add_one_port`, `queue_work`), check that every field and lock it uses is initialized and linked first. For each cleanup, check the worker is stopped before the data it uses is torn down.
- **Consequence:** userspace or a worker reaches a half-built object → action required.

## What NOT to flag

- READ_ONCE absence when the data is protected by a lock currently held.
- Races that existing memory barriers or lock coverage already close; read `references/locking.md` before asserting a barrier is missing.
- Theoretical races with no constructible interleaving.
- Races between paths the core already serializes (probe/remove, module init/exit), when you can name the serializing mechanism; open/release and file operations are not serialized against each other or against remove, so they still need a cited lock.
- Pre-existing low/medium issues the patch did not introduce.
- Style and checkpatch remarks; anything that needs lockdep, a build or a test run to confirm.

## References (load only when needed)

- references/locking.md, full locking invariant catalog (512 lines).
- references/rcu.md, RCU lifecycle and list rules.

## Sourcing

Stage text adapted from Sashiko (Apache-2.0). References reproduced from
masoncl/review-prompts (MIT).
