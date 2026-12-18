# Doctored skills: accessibility-review, appsec-compliance-review, clang-format

Evaluated in steering mode, December 2026. Small samples: read the numbers as
observations on these fixtures, not as rates.

## What changed

All three review skills were rewritten with `qodo-review-skill-doctor`
(1.0.0 → 2.0.0; clang-format gained a metadata block at 2.0.0):

- One-line quoted descriptions with the kind of diff, the review question,
  cross-file evidence and skip conditions.
- Every rule is an ID'd check with **Check**, **How to find**,
  **Consequence** and **Fix**; original rule text is kept under each check.
  A11Y-3 and A11Y-5 are split into sub-checks 3a–3c and 5a–5c (one per success
  criterion); the coverage grid counts nineteen checks.
- False-positive gates moved into "What NOT to flag" with every clause kept.
- Mode notes: accessibility-review and clang-format suit rules mode (atomic,
  mandatory checks); appsec-compliance-review suits steering (per-rule
  untrusted-input gates and repository context).
- Evaluation material moved from `skills/<name>/evals/` to
  `evaluations/<name>/`.

No rule was dropped or merged. clang-format CF-001 now states the Linux brace
style precisely (only function, class and namespace braces break); CF-009 no
longer reports include order, which `SortIncludes: Never` leaves to the author.

Workflow skills (`qodo-credit-usage-insights`, `qodo-recommend-reviewer`,
`qodo-calibrate-rules`): frontmatter only (quoted description with a "Not for"
clause, `variant: workflow`). They were linted, not reviewed; the
credit-usage self-tests pass.

## Full A/B: accessibility-review

Fixture: `fixtures/doctor-ab/` (React reports UI whose repository provides
accessible `Modal`, `Switch`, `TextField`, `Toast` and `IconButton`). Three
private repositories with identical code and review configuration,
cross-repository context disabled, neutral names and branch names: no skill,
1.0.0, 2.0.0. Three planted-change PRs and one clean-twin PR per arm.

| ID | Planted problem (the clean twin uses the repository component) |
|---|---|
| AX1 | hand-rolled `div role="switch"`: no `aria-checked`, not focusable, no name |
| AX2 | `aria-label="Submit"` on a button whose visible text is "Send report" |
| AX3 | success toast without a status role |
| AX4 | invalid email shown only by a red-border class, no error text |
| AX5 | overlay panel without dialog semantics or focus management |
| Lookalike | decorative `<img alt="">` and the labelled `IconButton` |

| Item | No skill | 1.0.0 | 2.0.0 |
|---|---|---|---|
| AX1 | 3/3 (RR) | 3/3, cited 3 (RR) | 3/3, cited 3 (AR/RR) |
| AX2 | **0/3** | 3/3, cited 3 (I) | 3/3, cited 3 (AR/RR/I) |
| AX3 | 3/3 (I) | 3/3, cited 3 (I/RR) | 3/3, cited 3 (I/RR) |
| AX4 | 3/3 (RR) | 3/3, cited 3 (RR) | 3/3, cited 3 (AR/RR) |
| AX5 | 3/3 (RR) | 3/3, cited 3 (RR) | 3/3, cited 3 (RR) |
| Lookalikes flagged | no | no | no |
| Skill-cited findings on clean twin | – | 0 | 0 |

Observations: the general reviewer missed only the label-in-name mismatch;
both skill versions found it in every run. The 2.0.0 skill raised the
colour-only error and the inaccessible switch to action required in some
runs. Both skill arms also added uncited maintainability notes pointing to the
repository components the planted change bypassed.

The A/B ran on commit `8dc2c70`. Review feedback then widened A11Y-9's search
step to controls whose visible text changes (the planted AX2 changes both)
and corrected the coverage-grid count.

## Smoke reviews (2.0.0 only, one planted-change PR each)

- **appsec-compliance-review**: a handler file with the five planted policy
  violations. Findings cited the skill for SEC-1 (no authentication on a funds
  transfer), SEC-2 (SQL built from request values), SEC-3 (server-side fetch of
  a request URL), SEC-4 (unguarded debug route) and SEC-5 (credentials in
  source).
- **clang-format**: `fixtures/smoke/` (a function with attached brace, space
  indentation and `if(` against the committed Linux-style `.clang-format`).
  One finding cited the skill for the formatting divergence.
