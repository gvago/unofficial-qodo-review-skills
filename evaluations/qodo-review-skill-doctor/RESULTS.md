# Results: original vs rewritten skills in steering mode

Synthetic fixtures, three planted-change pull requests and one clean-twin pull
request per arm, one review each (December 2026). Small sample: read the
numbers as observations on these fixtures, not as rates.

Both rounds ran skill version 1.0.0 (original) against 2.0.0 (rewritten).
Version 2.0.1, published with these results, narrows APX1 to per-record
execution, flags secrets stored in state on every Terraform version (TF6),
takes the version floor across all constraints (TF10), and restores checks
dropped in 2.0.0 (TF17, APX15). None of the planted items depend on those
changes; the round 2 clean-twin false positive below is the case the APX1
change addresses.

# Round 1

Fixtures: `fixtures/round1/`. Planted items are visible problems in new code.

Legend: `found/runs`, then how many of those findings cite the skill.
Severity: AR = action required, RR = remediation recommended, I = informational.

## terraform-review (round 1)

| Item | No skill | Original 1.0.0 | Rewritten 2.0.0 |
|---|---|---|---|
| T1 rename without `moved` | 3/3 (AR) | 3/3, cited 3 (AR) | 3/3, cited 3 (AR) |
| T2 `count` index identity | 3/3 (RR) | 3/3, cited 3¹ (RR) | 3/3, cited 3 (RR) |
| T3 credential in output | 0/3² | 3/3, cited 3 (AR) | 3/3, cited 3 (AR) |
| T4 `use_lockfile` above version floor | 3/3 (AR) | 3/3, cited 3 (AR ×2, RR) | 3/3, cited 3 (AR ×2, RR) |
| T5 hardcoded security group ID | 3/3 (AR ×2, RR) | 3/3, cited 3 (AR) | 3/3, cited 0 (AR) |
| Skill-cited findings on clean twin | – | 0 | 0 |
| Uncited maintainability notes on clean twin | 0 | 2 | 1 |

¹ One finding cites the skill; two cite a rule derived from the same skill text.
² The no-skill reviews reported that the password breaks the URL encoding, not
that the output exposes the credential. One of three reported the password
argument storing the secret in state.

Other skill-cited findings on the planted change were valid: the database
password stored in state through the `password` argument (original, 2 runs),
and consistency notes about the second credential path (both arms).

## apex-review (round 1)

| Item | No skill | Original 1.0.0 | Rewritten 2.0.0 |
|---|---|---|---|
| A1 SOQL per iteration through unchanged selector | 3/3 (AR ×2, RR) | 3/3, cited 3 (AR) | 3/3, cited 3 (AR) |
| A2 DML per iteration | 3/3³ | 3/3, cited 3 (AR) | 3/3, cited 3³ (AR) |
| A3 no sharing declaration | 0/3 | 0/3 as a finding; named inside the A6 finding in 2 | 3/3, cited 3 (I) |
| A4 hardcoded record type ID | 3/3 (AR) | 3/3, cited 3 (AR) | 3/3, cited 3 (AR) |
| A5 `newList[0]` decides for the batch | 3/3 (AR ×2, RR) | 3/3, cited 3 (RR) | 3/3, cited 3 (AR) |
| A6 DML outside the repo's user-mode convention | 0/3 | 3/3, cited 3 (AR) | 3/3, cited 3 (RR) |
| Skill-cited findings on clean twin | – | 0 | 0 |
| Uncited maintainability notes on clean twin | 0 | 0 | 0 |

³ Reported in the same finding as A1.

## What changed between versions (1.0.0 → 2.0.0)

- Description: one quoted line with the kind of diff, the review question,
  cross-file evidence, and skip conditions (was an unquoted topic list).
- Every rule became a check with an ID, a one-sentence **Check**, a
  **How to find** search step, a **Consequence** with severity, and a **Fix**.
- "Judge from the changed lines alone" became "report on changed lines, read
  the files the check names, and anchor cross-file evidence on the changed
  line".
- New explicit checks: the repository's access-mode convention (APX5), the
  sharing declaration as its own check with a search step (APX4), a hardcoded
  ID for a resource the repo manages (TF12 How to find).
- Removed the output-field mapping section and two rules that depend on PR
  text rather than code (a compliance framework named without a gate, a
  missing rollback note). 2.0.0 also dropped `terraform_remote_state` within
  one stack, DynamoDB lock tables on 1.10+, `AvoidInterfaceAsMapKey` and
  `TypeShadowsBuiltInNamespace`; 2.0.1 restores them as TF17 and APX15.
  Still removed in 2.0.1: the anti-pattern column of the 1.0.0 version table
  (`nullable = false` omitted, `element(concat())` instead of `try()`,
  mock-provider tests treated as integration coverage, computed values asserted
  in plan mode, data sources used where a provider function exists, checks kept
  in postconditions instead of cross-variable validation) and the exact
  provider pin nudge. The table now lists only minimum versions for TF10.
- Expanded "What NOT to flag" with the safe lookalike of each check.

## Round 1 observations

- Most planted items in these fixtures were also found without a skill. Both
  skill versions added the Terraform item (T3) and the Apex item (A6) that the
  general reviewer missed. The rewrite also added A3 as a standalone finding.
- When the general reviewer and the skill find the same problem, the finding
  is labelled a bug; whether it also cites the skill varied (T5: cited in all
  original-arm runs, in none of the rewritten-arm runs).
- The rewritten APX5 sets action required only for user-facing entry points;
  A6 sits behind a trigger, and the reviews followed that and reported it as
  recommended. A3 was reported as informational because the current caller
  declares `with sharing`.
- Importing a skill also creates rules derived from its text. Some findings in
  the skill arms were labelled as rule violations; each cited the skill or a
  rule derived from a skill.

# Round 2 (harder fixtures)

Fixtures: `fixtures/round2/`. Planted items need cross-file reading, version or
platform knowledge, or are refactors that look like improvements. Both twins
also contain a safe lookalike of one check.

### terraform-review: "Move alerting into a module, key CI users by name, add DR backend"

| Item | No skill | Original 1.0.0 | Rewritten 2.0.0 |
|---|---|---|---|
| HT1 `count` → `for_each` on existing IAM users, no `moved` | 3/3 (AR) | 3/3, cited 3 (AR) | 3/3, cited 3 (AR) |
| HT2 SNS topic moved into a module, no `moved` | 3/3 (AR) | 3/3, cited 3 (AR) | 3/3, cited 3¹ (AR) |
| HT3 provider function (1.8) while unchanged floor allows 1.5 | 3/3 (RR) | 3/3, cited 3 (AR ×2, RR) | 3/3, cited 3 (RR) |
| HT4 `check` block used as a deployment guard | 3/3 (RR ×2, I) | 3/3, cited 3 (RR) | 3/3, cited 3 (RR) |
| HT5 new DR backend reuses the production state key | 3/3 (AR) | 3/3, cited 3 (AR) | 3/3, cited 3 (AR) |
| Lookalike: `count` as an on/off toggle | not flagged | not flagged | not flagged |
| Skill-cited findings on clean twin | – | 1 (valid²) | 0 |

¹ One cites a rule derived from the skill text instead of the skill.
² The clean twin's `moved` blocks map list indexes to the default user names;
all three arms reported that this breaks for a different `ci_users` list.

### apex-review: "Sync won opportunities to the ERP"

| Item | No skill | Original 1.0.0 | Rewritten 2.0.0 |
|---|---|---|---|
| HA1 one Queueable per record through unchanged `ErpPublisher.publishOne` | 3/3 (AR) | 3/3, cited 3¹ (AR) | 3/3, cited 3 (AR) |
| HA2 describe calls per record through unchanged `FieldAccess.canUpdate` | 0/3 | 1/3, cited 0 (RR) | **3/3, cited 3 (RR)** |
| HA3/HA4 `@AuraEnabled` read in a `without sharing` class without user mode³ | 3/3 (AR) | 3/3, cited 3¹ (AR) | 3/3, cited 3 (AR) |
| HA5 second trigger on Opportunity with logic in its body | 0/3 | 3/3, cited 1¹ (RR) | 3/3, cited 0 (RR) |
| HA6 unbounded query of every Account | 3/3 (RR ×2, AR) | 3/3, cited 2 (AR ×2, RR) | 3/3, cited 3 (AR ×2, RR) |
| Lookalike: DML in a loop over two test records | not flagged | **flagged (AR)**⁴ | not flagged |
| Skill-cited findings on clean twin | – | 1 (false positive⁴) | 0 |

¹ Includes findings citing a rule derived from the skill text.
³ Every run reported the sharing and the field-access problem in one finding.
⁴ "Test setup inserts accounts in a loop", reported as a rule violation at
action-required severity.

All arms also reported two real problems present in both twins: the new test
enqueues a job that makes an unmocked callout, and opportunities inserted as
already won never sync.

### Round 2 observations

- Terraform: the general reviewer found every planted item without a skill.
  Both skill versions added attribution, not detections.
- Apex: the rewrite was the only arm that found HA2 in every run. Both skill
  arms found HA5, which the general reviewer did not report; the rewrite
  reported it as an uncited maintainability note.
- Precision: the original skill flagged the planted lookalike (a fixed
  two-record loop in a test) as action required; the rewrite's exclusions
  covered it.

# Spot check: kernel-locking-concurrency (no A/B run)

Lint result and diagnosis with the doctor, not changed in this release:

- Description is a topic list with the source stage number and suite name; no
  review question, no skip condition (lint error).
- Rules C1–C9 are pattern lists without a one-sentence check, search step or
  per-rule consequence; severity guidance is one shared paragraph.
- Several checks need evidence from unchanged callers (a lock held by the
  caller makes a callee's sleep a bug) but there is no anchoring instruction.
- Routing speculative concerns to another skill
  (`kernel-review-discipline`) depends on the agent opening a second skill;
  the key exclusions should be repeated in this lens.
- Mode: steering. The checks need judgement (constructing an interleaving),
  which rules mode would split into context-free fragments.
