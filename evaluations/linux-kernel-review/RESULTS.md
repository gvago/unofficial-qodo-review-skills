# linux-kernel-review suite 2.0.0: evaluation in steering mode

Synthetic fixtures, December 2026. Small sample: read the numbers as
observations on this fixture, not as rates.

## What changed (1.0.0 → 2.0.0)

All nine skills were rewritten with `qodo-review-skill-doctor`:

- One-line quoted descriptions with the kind of diff, the review question,
  cross-file evidence and skip conditions (no stage numbers in the gate).
- Every rule is an ID'd check (existing IDs kept) with **Check**, **How to
  find**, **Consequence** and severity; the separate output-mapping sections
  were folded into the Consequence lines in plain severity words.
- Each lens carries its own "What NOT to flag" list, including the
  false-positive exclusions from `kernel-review-discipline`, because a review
  agent in steering mode may not open a second skill.
- `kernel-subsystem-guides` keeps its trigger table; the orchestrator keeps
  its routing table.

Rule mapping: no rule was dropped or merged.

| Skill | Old → new |
|---|---|
| linux-kernel-review | review order, "assume bugs/prove it", "diff not tree", severity and evidence mapping, "few proven findings" → K1–K6 |
| kernel-change-intent | I1–I5 → I1–I5 |
| kernel-execution-flow | F1–F4 → F1–F4; F5 added for the "uninitialized or stale values" the old description promised |
| kernel-resource-lifecycle | L1–L5 → L1–L5 |
| kernel-locking-concurrency | C1–C9 → C1–C9 |
| kernel-security-audit | S1–S5 → S1–S5 |
| kernel-driver-hardware | H1–H6 → H1–H6 |
| kernel-subsystem-guides | mandatory guide loading → G1, RCU check → G2, subjective review on request → G3 |
| kernel-review-discipline | core principle, dedup, conflict resolution, false-positive guide, pre-existing filter, severity calibration, specificity → D1–D7 |

Mode: steering for all nine. The checks depend on callers, lock owners and
teardown paths outside the hunk; rules mode would drop the search steps and
exclusions.

## Full A/B: kernel-locking-concurrency and kernel-resource-lifecycle

Fixture: `fixtures/doctor-ab/` (an I2C sensor driver; `base/`, planted
`defect/` overlay, `clean/` twin). Five private repositories with identical
code and review configuration, cross-repository context disabled, neutral
names and branch names: no skill; locking 1.0.0; locking 2.0.0; lifecycle
1.0.0; lifecycle 2.0.0. Each skill imported, set to steering, scoped to its
own repository. Three planted-change PRs and one clean-twin PR per arm.

| ID | Planted problem |
|---|---|
| KL1 | `threshold_store` calls the unchanged `acme_hw_write` (mutex + I2C) under `spin_lock_irqsave` |
| KL2 | `mode_store` takes `cfg_lock` then `io_lock` (inside `acme_hw_write`), reversing the order documented in the README and used by `acme_hw_reset` |
| KL3 | `alerts++` in the IRQ thread outside the spinlock that guards every other access |
| KR1 | `alert_work` never cancelled before `remove`/devm teardown frees what it uses |
| KR2 | `kmalloc`ed `alert_buf` leaked on later probe error paths |
| KR3 | `of_get_child_by_name` reference never dropped |
| Lookalike | `devm_kasprintf` label with no explicit free |

`found/3`, then how many of those findings cite the skill or a rule derived
from it. AR action required, RR recommended, I informational.

| Item | No skill | Locking 1.0.0 | Locking 2.0.0 | Lifecycle 1.0.0 | Lifecycle 2.0.0 |
|---|---|---|---|---|---|
| KL1 | 3/3 (AR) | 3/3, cited 3 (AR) | 3/3, cited 3 (AR) | 3/3, cited 0 (AR) | 3/3, cited 0 (AR) |
| KL2 | 1/3 (RR) | 1/3, cited 0 (I) | 2/3, cited 0 (I) | 0/3 | 0/3 |
| KL3 | 3/3 (RR) | 3/3, cited 3 (RR/I) | 3/3, cited 3 (RR) | 3/3, cited 0 (RR) | 3/3, cited 0 (RR) |
| KR1 | 3/3 (AR) | 3/3, cited 3 (AR) | 3/3, cited 3 (AR) | 3/3, cited 1 (AR) | **3/3, cited 3** (AR) |
| KR2 | 3/3 (I–AR) | 3/3, cited 0 (I) | 3/3, cited 0 (I) | 3/3, cited 1 (I) | **3/3, cited 3** (I) |
| KR3 | 3/3 (I) | 3/3, cited 0 (I) | 3/3, cited 0 (I) | 3/3, cited 1 (I) | **3/3, cited 3** (I) |
| Lookalike flagged | no | no | no | no | no |
| Skill-attributed false positives (all 4 runs) | – | **4, action required** | 0 | **4, action required** | 0 |

The false positive in both 1.0.0 arms, in every run including the clean twin,
claimed that the sysfs attributes registered through the driver's
`dev_groups` can be read before `probe()` runs. The driver core creates
those attributes after `probe()` succeeds. It came from a rule derived from
the 1.0.0 skill text on publishing objects before they are initialized.

All arms also reported a real problem in the clean twin: its devm cleanup
order frees `alert_buf` before the action that cancels the alert work runs.
That is a fixture defect, counted as a valid finding, not a false positive.

Observations:

- The reviewer without a skill already found every planted item except the
  lock-order inversion (KL2), which every arm found at most twice.
- The 2.0.0 lifecycle lens attached its citation to its own items in every
  run; 1.0.0 did so once. The 2.0.0 locking lens did not cite KL2 when it
  found it.
- Both 2.0.0 lenses removed the recurring action-required false positive.

## Smoke review: all nine 2.0.0 skills together

One planted-change PR on the same driver in a repository holding all nine
skills. Findings cited `kernel-locking-concurrency`, `kernel-resource-lifecycle`
and `kernel-subsystem-guides`; KL1, KL3, KR1, KR2 and KR3 were reported, KL2
was not, and no false positive was skill-attributed. Discovery imported the
orchestrator and `kernel-subsystem-guides` some minutes after the other seven.

## Version note

The A/B used the 2.0.0 skills at commit `abafb3f`. Review feedback then
changed three lines: `kernel-driver-hardware` H2 (scatter-gather mapping
returns a segment count) and H4 (disable the source, then `synchronize_irq`),
and one `kernel-locking-concurrency` exclusion (serialization by the core
must be named; file operations are not serialized against `remove`). The
first two lenses were not part of the A/B; the exclusion change does not
affect the planted items.
