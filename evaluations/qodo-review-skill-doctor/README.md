# qodo-review-skill-doctor: evaluation material

Author-side material for checking a skill rewrite in steering mode. Do not copy
this folder into a repository that Qodo reviews: it contains the planted-item
list and the clean twins.

The doctor was applied to `terraform-review` and `apex-review` (version 1.0.0 →
2.0.0). Each original and rewritten skill was then compared on synthetic
pull requests, with a third arm that has no skill.

## Design

- **Arms.** Three private repositories per skill with identical code, identical
  review configuration (skill steering on, local skill discovery off), and no
  other skills scoped to them:
  - original skill (1.0.0), imported, steering, scoped to its own repository;
  - rewritten skill (2.0.0), imported, steering, scoped to its own repository;
  - no skill.
- **Fixtures** (`fixtures/<skill>/`): `base/` is the main branch; `defect/` and
  `clean/` are overlays applied on top of it. The planted change and the clean
  twin make the same feature change; only the planted problems differ. No hint
  comments.
- **Runs.** Per arm: three pull requests of the planted change and one of the
  clean twin, each from its own branch, with identical titles and descriptions.
- **Scoring.** Each planted item per run: found (any source), found with a
  citation of the skill, and the severity shown. Every other finding is
  adjudicated as valid or false positive. Skill-cited findings on the clean twin
  are false positives unless real.

## Planted items

### terraform-review (`fixtures/terraform`)

PR: "Add reporting warehouse database and team export buckets".

| ID | File | Planted problem | Rewritten-skill check |
|---|---|---|---|
| T1 | `logging.tf` | `aws_s3_bucket.logs` renamed to `access_logs` with no `moved` block | TF1 |
| T2 | `exports.tf` | export buckets created with `count` over a list, addressed by `count.index` | TF2 |
| T3 | `outputs.tf` | output embeds the database password in a connection URL (marked sensitive) | TF5 |
| T4 | `backend.tf` | `use_lockfile` added while unchanged `versions.tf` allows Terraform 1.9 | TF10 |
| T5 | `reporting_db.tf` | literal security group ID while `aws_security_group.db` is managed in the repo | TF12 |

Clean twin: `moved` block, `for_each` over a set, endpoint and secret ARN
outputs with an RDS-managed password, `required_version` raised to 1.10, and a
reference to `aws_security_group.db`.

### apex-review (`fixtures/apex`)

PR: "Create kickoff tasks when enterprise opportunities are won".

| ID | File | Planted problem | Rewritten-skill check |
|---|---|---|---|
| A1 | `OpportunityKickoffService.cls` | SOQL per loop iteration through unchanged `ContactSelector.selectPrimaryForAccount` (a bulk method exists) | APX1 |
| A2 | `OpportunityKickoffService.cls` | `insert` of one Task per loop iteration | APX1 |
| A3 | `OpportunityKickoffService.cls` | class does DML with no sharing declaration | APX4 |
| A4 | `OpportunityKickoffService.cls` | hardcoded record type ID | APX8 |
| A5 | `OpportunityTriggerHandler.cls` | `newList[0].IsWon` decides for the whole trigger batch | APX9 |
| A6 | `OpportunityKickoffService.cls` | plain `insert` while the repo's DML and queries use user mode | APX5 |

Clean twin: one bulk query through `selectPrimaryByAccountIds`, one
`Database.insert(tasks, AccessLevel.USER_MODE)`, `with sharing`, record type
looked up by developer name, and the new service called with the filtered list.

## Reproduce

1. For each arm create a repository from `fixtures/<skill>/base/`, add the
   repository's review configuration with skill steering enabled, and (for the
   skill arms) the skill folder under `skills/`. Use the 1.0.0 skill from this
   repository's history for the original arm.
2. Import the skills, set them to steering, keep the scope to their own
   repository, and confirm by readback before opening pull requests.
3. Create branches `defect-1..3` (base + `defect/`) and `clean-1`
   (base + `clean/`), and open one pull request per branch with the same title
   and description.
4. Score each review against the tables above. See `RESULTS.md`.
