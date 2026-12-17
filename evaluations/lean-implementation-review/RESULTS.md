# Results: lean-implementation-review 5.0.0 (steering)

Real Qodo PR reviews on the fixtures in this folder, December 2026. Each cell
is the number of runs in which the item was reported (by any reviewer
component), out of the runs for that arm. Synthetic fixtures; a small number
of runs. Treat this as a check that the lens does what it says, not as a
measure of coverage on real code.

## Python (3 runs per arm)

| Item | Check | Without lens | With lens |
|------|-------|--------------|-----------|
| P1 duplicate customer read (second read in an unchanged service) | L1 | 2/3 | 2/3 |
| P2 duplicate tax-profile call | L1 | 3/3 | 3/3 |
| P3 three flag calls where a batch call exists | L2 | 3/3 | 2/3 |
| P4 sibling handler keeps the per-item loop | L5 | 0/3 | 3/3 |
| P5 error handling matches message text | L6 | 0/3 | 3/3 |
| P6 grouping re-implements a repository helper | L7 | 0/3 | 3/3 |
| P7 unused parameter | L9 | 1/3 | 2/3 |
| P8 second query re-fetches rows the first query identified | L3 | 0/3 | 3/3 |
| P9 hand-written loop where `max(..., default=None)` does it | L8 | 0/3 | 3/3 |
| P10 one-use class | L9 | 0/3 | 3/3 |
| P11 one invoice query per customer in a loop | L4 | 3/3 | 3/3 |
| P12 the same totals computed in two places | L10 | 0/3 | 0/3 |

Clean twin: 0 lens findings (1 run with the lens, 1 without).

## TypeScript (1 run with lens 5.0.0; 3 runs without lens)

| Item | Check | Without lens | With lens |
|------|-------|--------------|-----------|
| T1 duplicate employee read (second read in an unchanged service) | L1 | 0/3 | 1/1 |
| T2 duplicate payroll call | L1 | 3/3 | 1/1 |
| T3 three toggle calls where a batch call exists | L2 | 2/3 | 1/1 |
| T4 sibling route keeps the per-item loop | L5 | 0/3 | 1/1 |
| T5 error handling matches message text | L6 | 0/3 | 1/1 |
| T6 grouping re-implements a repository helper | L7 | 0/3 | 1/1 |
| T7 unused option | L9 | 0/3 | 1/1 |
| T8 second query re-fetches rows the first query identified | L3 | 0/3 | 1/1 |

## Notes

- Duplicate calls and per-item queries that are visible inside the diff (P2,
  P3, P11, T2, T3) are often reported by the general reviewer as bugs. When
  both report the same thing, the review shows it once, under the general
  reviewer. The lens adds most where the evidence sits outside the diff (P4,
  T1, T4), for re-fetch queries (P8, T8) and for maintainability items (P5,
  P6, P9, P10, T5–T7).
- The weakest check in these runs is L10 (near-duplicate computations, P12).
- The general reviewer also reported issues unrelated to the lens in both arms
  (for example missing tests). They do not change the comparison.
