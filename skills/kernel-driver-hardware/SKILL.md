---
name: kernel-driver-hardware
description: "Use when a PR diff in a Linux kernel driver touches hardware interaction: MMIO registers, clocks and power domains, DMA mapping and descriptor rings, memory barriers, IRQ request/handlers, endianness conversion, reset delays, or probe/remove/suspend/resume state handling. Answers: is every hardware access legal in the device state where it happens, correctly ordered, and torn down safely? Flags register access with clocks or power off or after reset/suspend, dma_map without unmap on every path, missing dma_wmb before a doorbell, DMA from stack buffers, missing or double cpu_to_le/be conversion, IRQ handlers racing teardown or enabled before their data is ready, ring index bugs on wrap, and busy-waits without timeout, using probe, remove and PM callbacks in unchanged files. Skip for purely generic software logic (VFS, core networking, core mm). Part of the linux-kernel-review suite."
license: Apache-2.0
metadata:
  author: Sashiko contributors / Chris Mason
  adapted_by: gvago
  source: https://github.com/sashiko-dev/sashiko (Apache-2.0), references from masoncl/review-prompts (MIT)
  variant: review
  version: 2.0.0
---

# kernel-driver-hardware

A review lens for one question about changed driver code: **is every
hardware access legal in the device state where it happens, correctly
ordered, and torn down safely?** If the diff is purely generic software logic
(VFS, core networking), this lens has no findings; say so and stop. It
supplies review criteria; it does not run tools.

## How to apply

1. Run every check below (H1–H6) against the changed code. Quote the check's
   **Check** line as the guidance behind each finding and give its ID.
2. Establish the device state machine the driver implies: probe, open, start,
   stop, reset, suspend/resume, remove. Every hardware touch must be legal in
   the state where it happens.
3. Read beyond the hunk: open the driver's probe, remove, open/stop, PM
   callbacks and IRQ handler, including unchanged ones, to learn when clocks,
   power, IRQs and DMA are set up and torn down.
4. Report only on changed lines. When the conflicting state change is in an
   unchanged callback, anchor on the changed hardware access and cite the
   callback by file and line.
5. Verify ordering explicitly; never assume the compiler or bus preserves the
   intended order without a barrier. Cite datasheet constraints only as stated
   in the code or comments; do not invent hardware behaviour. A concern you
   can state only speculatively is reported at most as recommended. You cannot
   build, boot or run the hardware.

## Checks

### H1. Register access in an illegal state
- **Check:** Registers must not be accessed before their clocks and power domains are enabled, or after reset, suspend or remove has torn that state down.
- **How to find:** For each changed `readl`/`writel`/`ioread*`/`iowrite*`/`regmap_*`, find the path that reaches it and check `clk_prepare_enable`, `pm_runtime_get*` or power-on happened first and was not undone (`clk_disable_unprepare`, `pm_runtime_put`, suspend, remove) in between.
- **Consequence:** bus hang, external abort or silent wrong value → action required.

### H2. DMA mapping or ordering error
- **Check:** Every `dma_map_*` must have a matching unmap on all paths, descriptor writes must be ordered before the doorbell with `dma_wmb()` (and reads after ownership checks with `dma_rmb()`), and DMA buffers must not live on the stack or be misaligned.
- **How to find:** Pair each changed `dma_map_single`/`dma_map_page`/`dma_map_sg` with its unmap on success and error paths. For `dma_map_single`/`dma_map_page` check `dma_mapping_error()`; for `dma_map_sg` check that a returned segment count of 0 is treated as failure and that the returned count, not the original `nents`, is used to program the device (unmap still takes the original `nents`). Between the last descriptor write and the doorbell `writel`, look for `dma_wmb()` (or a `writel` that orders, not `writel_relaxed`). Check buffers passed to DMA are heap-allocated and suitably aligned.
- **Consequence:** device reads stale descriptors, IOMMU faults, or memory corruption → action required.

### H3. Endianness conversion missing or doubled
- **Check:** Values in hardware-shared structures must be converted with `cpu_to_le*`/`cpu_to_be*` and back exactly once.
- **How to find:** For each changed field of a descriptor or hardware struct, check the field type (`__le32`/`__be32`) and that writes use `cpu_to_*` and reads `*_to_cpu`. A conversion applied to an already-converted value, or a plain `u32` written to a `__le32`, is a finding.
- **Consequence:** works on little-endian, fails on big-endian hosts → action required for a driver built for big-endian platforms; recommended otherwise.

### H4. IRQ handler races setup or teardown
- **Check:** An IRQ must not be enabled before the data its handler uses is ready, and teardown must call `free_irq()`, or disable the source and then `synchronize_irq()`, before freeing or resetting that data; disabling the source alone does not wait for a handler that is already running.
- **How to find:** In probe, compare the position of `request_irq`/`devm_request_irq` with the initialization of every field the handler reads. In remove, stop and suspend, check the IRQ is freed or synchronized before those fields are freed or reset. With `devm_request_irq`, remember the IRQ is freed after remove returns.
- **Consequence:** handler runs on uninitialized or freed state → action required.

### H5. Ring or queue state error
- **Check:** Hardware rings must not be accessed before they are initialized for the current hardware state, and producer/consumer index math must be correct on wrap.
- **How to find:** For each changed ring access, check the ring was (re)initialized after the last reset. For index arithmetic, check wrap uses the ring size mask or modulo consistently and full/empty conditions are distinguishable.
- **Consequence:** device processes garbage descriptors, or the queue stalls → action required.

### H6. Missing delay or unbounded wait
- **Check:** Required delays after reset or power transitions must be present, and busy-wait loops polling hardware must have a timeout.
- **How to find:** For each changed reset or power sequence, check for the delay the code comments or neighbouring drivers state. For each `while (!(readl(...) & BIT))` style loop, check for a timeout or use of `readl_poll_timeout`.
- **Consequence:** hang when the hardware does not respond → recommended for unlikely-stuck waits; action required for a wait on a path that can hang the system.

## What NOT to flag

- Generic software logic, return no findings for non-hardware diffs.
- Barrier "hardening" where existing locks already order the accesses.
- Delay-length tuning without evidence the current value fails.
- Hardware behaviour not stated in the code, comments or bindings; do not invent datasheet facts.
- devm_-managed resources whose release order is already correct.
- Pre-existing low/medium issues the patch did not introduce, and concerns you cannot prove against the code.
- Style and checkpatch remarks; anything that needs hardware or a test run to confirm.

## Sourcing

Stage text adapted from Sashiko (Apache-2.0). For driver-subsystem
specifics (i2c, hid, tty, pci, ata...), kernel-subsystem-guides carries the
per-subsystem invariant files.
