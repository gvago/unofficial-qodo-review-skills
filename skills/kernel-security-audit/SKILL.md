---
name: kernel-security-audit
description: "Use when a PR diff in Linux kernel code handles data from an untrusted source: copy_from_user/get_user, ioctl or syscall arguments, netlink attributes, network packets, filesystem images, USB/firmware or device-supplied data, or copies data back with copy_to_user/put_user. Answers: can an unprivileged, remote or malicious-device input reach the changed code and overflow a buffer, wrap an integer, race a check, leak kernel memory or gain privilege? Flags out-of-bounds index or length use, integer overflow or truncation feeding sizes and offsets, double fetches and check-then-use windows, uninitialized struct fields or padding copied to userspace, and missing or wrong capability checks, tracing the value from its entry point in unchanged files to the changed use. Skip for diffs that only touch values provably derived from trusted kernel state. Part of the linux-kernel-review suite."
license: Apache-2.0
metadata:
  author: Sashiko contributors / Chris Mason
  adapted_by: gvago
  source: https://github.com/sashiko-dev/sashiko (Apache-2.0), references from masoncl/review-prompts (MIT)
  variant: review
  version: 2.0.0
---

# kernel-security-audit

A review lens for one question about changed kernel code: **can untrusted
input reach it and corrupt memory, leak kernel data, or gain privilege?** It
takes an attacker's view of every point where untrusted input reaches
sensitive code. It supplies review criteria; it does not run tools.

## How to apply

1. Run every check below (S1–S5) against the changed code. Quote the check's
   **Check** line as the guidance behind each finding and give its ID.
2. Map the data boundaries first: what enters from userspace
   (`copy_from_user`, `get_user`, ioctl args, netlink attrs, syscall params),
   from the network, or from untrusted hardware/firmware.
3. Read beyond the hunk: follow each untrusted value from its entry point to
   every use, through helpers and callers in unchanged files. A missing or
   weak validation between entry and use is the finding.
4. Report only on changed lines. When the entry point or the unsafe use is in
   an unchanged file, anchor on the changed line on the path and cite the
   other end by file and line. State the attacker precondition (unprivileged
   user, network peer, malicious device, `CAP_*` holder).
5. Reachability by untrusted, remote or unprivileged input raises severity;
   believed unreachability never lowers it. A concern you can state only
   speculatively is reported at most as recommended. You cannot build, boot,
   fuzz or run tests.

## Checks

### S1. Out-of-bounds read or write
- **Check:** An index, offset or length influenced by untrusted input must be bounds-checked against the real buffer size before use.
- **How to find:** For each changed array index, pointer arithmetic, `memcpy`/`strcpy`/`copy_from_user` length, trace the value back to its source. Check the bound uses the destination's actual size (`sizeof`, allocated length), `<` vs `<=`, and is applied before every use, not only the first.
- **Consequence:** memory corruption or kernel memory disclosure → action required with an untrusted path; recommended when the source is privileged.

### S2. Integer overflow, underflow or truncation
- **Check:** Arithmetic on untrusted values that feeds an allocation size, offset or loop bound must not overflow or underflow, and a check done at one width must not be bypassed by a truncating cast.
- **How to find:** For each changed `kmalloc(n * size)`, `a + b` used as a length, subtraction from a length, and cast from `u64`/`size_t` to `int`/`u32`, check for `array_size`/`struct_size`/`check_*_overflow` or an explicit bound before the operation, and that the checked variable has the same width as the used one.
- **Consequence:** undersized allocation then overflow → action required with an untrusted path; recommended when the source is privileged.

### S3. Time-of-check to time-of-use
- **Check:** A value must not be validated in one window and used in another where it can change, such as a second fetch from userspace or a state change by another context.
- **How to find:** Look for the same user pointer read twice (`get_user`/`copy_from_user` of a header, then of the full struct) with the checked field re-read. Look for a permission or state check before a lock is taken or before a sleep, with the use after.
- **Consequence:** validated value replaced before use → action required with an untrusted path.

### S4. Kernel memory leaked to userspace
- **Check:** Data copied to userspace must not contain uninitialized fields, padding holes, kernel pointers or stale heap content.
- **How to find:** For each changed `copy_to_user`/`put_user`/`nla_put`/`simple_read_from_buffer` of a struct, check the struct is zeroed (`= {}` with no padding, `memset`, `kzalloc`) or every field and hole is written. Check error paths for `%p`-style pointer output and partially filled buffers.
- **Consequence:** KASLR bypass or heap disclosure → action required.

### S5. Privilege escalation vector
- **Check:** Privileged operations must check the right capability against the right credential and namespace, and state changes must not be ordered so an unprivileged step gains a privileged effect.
- **How to find:** For each changed ioctl/sysfs/netlink handler that changes system state, find the `capable()`/`ns_capable()`/`file_ns_capable()` check and confirm it runs before the effect and against the intended credential (opener vs current). Compare with sibling handlers in the same file.
- **Consequence:** unprivileged user gains privileged effect → action required.

## What NOT to flag

- Bounds checks on values provable to originate only from trusted kernel state.
- Constructs that look unsafe but sit behind capability checks you can cite; cite them and dismiss instead.
- Hardening suggestions (e.g. "use strscpy everywhere") without a proven vulnerable path.
- Defensive checks with no proven untrusted source.
- Pre-existing low/medium issues the patch did not introduce.
- Style and checkpatch remarks; anything that needs a build, fuzzer or test run to confirm.

## Sourcing

Stage text adapted from Sashiko (Apache-2.0).
