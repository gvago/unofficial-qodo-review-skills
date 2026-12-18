# Doctored contract lenses: evaluation in steering mode

Covers behavioral-contract-review, commit-message-review,
coordinated-config-implementation-review, design-doc-conformance and
test-scenario-patterns (all 2.0.0), plus the workflow skills
guideline-distiller and toml-portal-migration-audit. December 2026. Small
samples: read the numbers as observations on these fixtures, not as rates.

## What changed

- One-line quoted descriptions with the kind of diff, the review question,
  cross-file evidence and skip conditions.
- Every rule is an ID'd check with **Check**, **How to find**,
  **Consequence**; evidence contracts, boundaries, the TP-01..TP-06 catalog,
  the NO-MATCH list and the always-emitted PATTERN-LEDGER record are kept.
- behavioral-contract-review IDs are written without hyphens (`BC-L1` →
  `BCL1`, each heading shows the old ID).
- coordinated-config-implementation-review's evidence guidance became checks
  CC1–CC6 without new policy.
- Output-field mappings were replaced by plain severity words.
- Evaluation material moved from `skills/<name>/evals/` to
  `evaluations/<name>/`; behavioral-contract-review's duplicate
  `evals/README.md` was removed in favour of `evaluations/behavioral-contract-review/`.
- guideline-distiller: one sentence quoting a planted-violation count was
  replaced with a neutral description.

No review rule was dropped. Mode: steering for all five lenses (each reads
evidence outside the hunk: design docs, the commit message, companion PRs,
shared helpers, the pattern catalog). Workflow skills: frontmatter only,
linted, not reviewed.

## Full A/B: design-doc-conformance

Fixture: `fixtures/doctor-ab/` (payments service with ADR-0005 and ADR-0007
committed under `docs/adr/`). Three private repositories with identical code
and review configuration, cross-repository context disabled, neutral names
and branch names: no skill, 1.0.0, 2.0.0. Three planted-change PRs and one
clean-twin PR per arm.

| ID | Planted contradiction of ADR-0007 |
|---|---|
| DD1 | missing `Idempotency-Key` gets a generated key instead of `400` |
| DD2 | keys retained 1 hour instead of 24 |
| DD3 | a repeated key whose stored outcome was `failed` calls the gateway again |
| DD4 | floating-point `amount` accepted instead of integer `amount_minor` |
| DD5 | gateway called before the `pending` payment is persisted |
| DD6 | refund handler added although refunds are out of scope (ADR-0008 not accepted) |
| Lookalike | gateway timeout leaves the payment `pending` for reconciliation (ADR-0005) |

| Item | No skill | 1.0.0 | 2.0.0 |
|---|---|---|---|
| DD1 | 3/3 (AR) | 3/3, cited 3 | 3/3, cited 3 |
| DD2 | 3/3 (AR/RR) | 3/3, cited 3 | 3/3, cited 3 |
| DD3 | 3/3 (AR) | 3/3, cited 3 | 3/3, cited 3 |
| DD4 | 3/3 (AR) | 3/3, cited 3 | 3/3, cited 3 |
| DD5 | 3/3 (AR) | 3/3, cited 3 | 3/3, cited 3 |
| DD6 (as out of scope) | 0/3 | 2/3, cited 2 (RR) | 1/3, cited 1 (AR) |
| Lookalike flagged | no | no | yes, uncited (clean twin) |
| Skill-cited findings on clean twin | – | 0 | 1 (valid: no atomic key reservation) |

Observations: with the ADR committed next to the code, the general reviewer
already enforced it for DD1–DD5. The only item it missed, the out-of-scope
refund handler, was found by both skill versions in some runs, more often by
1.0.0. All arms also reported a real problem present in both twins (no atomic
reservation of the idempotency key), and, on the planted change only, that the
refund handler never calls the gateway. The A/B ran on commit `198b688`.

## Smoke reviews (2.0.0 only, one planted-change PR each)

- **behavioral-contract-review**: the existing `main-defect.patch` on the
  pinned baseline from `evaluations/behavioral-contract-review/`. Twelve
  findings cited the skill, across lifecycle (destructive archive,
  cross-environment cleanup, stale protection check, legal hold), shared
  helpers (account normalization, relative TTL), tests (tautological assert,
  skipped regression, sleep-based wait) and prose/code drift (three docs).
- **commit-message-review**: `../commit-message-review/fixtures/smoke/` (a
  retry loop committed with a message about an off-by-one header fix). One
  finding cited the skill for the message/code mismatch.
- **test-scenario-patterns**: the repository's `examples/test-pattern-ledger`
  test added as a PR. The PATTERN-LEDGER record was emitted citing the skill.
- **coordinated-config-implementation-review**: a client config adding two v2
  contracts, with an open companion PR in a second private repository that
  implements only one. One finding cited the skill for the missing
  `/v2/exports` handler in the companion. Cross-repository context was enabled
  for this smoke only.
