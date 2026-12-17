# Results: lean-implementation-review 3.0.0 (steering)

Real Qodo PR reviews on the fixtures in this folder, December 2026. Each cell
is the number of runs in which the item was reported (by any reviewer
component), out of the runs for that arm. Synthetic fixtures; a small number
of runs. Treat this as a check that the lens does what it says, not as a
measure of coverage on real code.

## Python (3 runs per arm)

| Item | Check | Without lens | With lens |
|------|-------|--------------|-----------|
| P1 duplicate customer read (second read in an unchanged service) | L1 | 2/3 | 3/3 |
| P2 duplicate tax-profile call | L1 | 3/3 | 3/3 |
| P3 three flag calls where a batch call exists | L2 | 3/3 | 3/3 |
| P4 sibling handler keeps the per-item loop | L4 | 0/3 | 3/3 |
| P5 error handling matches message text | L5 | 0/3 | 3/3 |
| P6 grouping re-implements a repository helper | L6 | 0/3 | 3/3 |
| P7 unused parameter | L8 | 3/3 | 3/3 |
| P8 second query re-fetches rows the first query identified | L2 | 0/3 | 1/3 |
| P9 hand-written loop where `max(..., default=None)` does it | L7 | 0/3 | 2/3 |
| P10 one-use class | L8 | 0/3 | 3/3 |

Clean twin: 0 lens findings in 2 runs.

## TypeScript (2 runs with lens 3.0.0; 3 runs without lens)

| Item | Check | Without lens | With lens |
|------|-------|--------------|-----------|
| T1 duplicate employee read (second read in an unchanged service) | L1 | 0/3 | 2/2 |
| T2 duplicate payroll call | L1 | 3/3 | 2/2 |
| T3 three toggle calls where a batch call exists | L2 | 2/3 | 2/2 |
| T4 sibling route keeps the per-item loop | L4 | 0/3 | 2/2 |
| T5 error handling matches message text | L5 | 0/3 | 2/2 |
| T6 grouping re-implements a repository helper | L6 | 0/3 | 2/2 |
| T7 unused option | L8 | 0/3 | 2/2 |
| T8 second query re-fetches rows the first query identified | L2 | 0/3 | 1/2 |

Clean twin: 1 lens finding in 1 run, the expected `T-lean-1` (a function left
without callers).

## Notes

- Duplicate calls that are visible inside the diff (P2, P3, T2, T3) are often
  reported by the general reviewer as bugs. When both report the same thing,
  the review shows it once, under the general reviewer. The lens adds most
  where the evidence sits outside the diff (P1, P4, T1, T4) and for
  maintainability items (P5–P10, T5–T7).
- The general reviewer also reported issues unrelated to the lens in both arms
  (for example a docstring that overstates which totals are discounted, and a
  `date` value in a response dict). They do not change the comparison.
- The weakest check is L2's "second query re-fetches rows" case (P8, T8).
