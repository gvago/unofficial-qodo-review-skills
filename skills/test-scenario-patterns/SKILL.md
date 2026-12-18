---
name: test-scenario-patterns
description: "Use when a PR diff adds or changes test scenarios (test functions, pytest.mark.parametrize rows, test classes) in tests/. Answers: does every added or changed test scenario follow one of the team's approved test patterns, and which one? Classifies EVERY added or modified scenario against the approved pattern catalog (TP-01..TP-06), flags scenarios that match no pattern (NO-MATCH, including tests without assertions, real sleeps or real network calls), and always emits one PATTERN-LEDGER finding listing every scenario with its matched pattern, including scenarios that are compliant. Findings are reported even when the tests pass. Skip diffs that change no test scenario (non-test code, fixtures or test helpers only)."
license: Apache-2.0
metadata:
  author: gvago
  variant: review
  version: 2.0.0
---

# Test scenario pattern ledger

A review lens for one question: **does every added or changed test scenario
follow one of the team's approved test patterns, and which one?**

Our team only accepts test scenarios that follow one of the approved patterns
below. Reviewers need an explicit record for every scenario, not only for
problems: a clean review must still say WHY each scenario was accepted. The
catalog is a template; replace it with your own patterns.

## How to apply

1. Run both checks below (TSP1, TSP2). Quote the check's **Check** line as the
   guidance behind each finding and give its ID.
2. Enumerate every test scenario added or modified in the diff. A scenario is
   one test function, or one row of a `pytest.mark.parametrize` table. Read
   the whole test function, and the fixtures and fakes it uses, before
   classifying.
3. For each scenario, decide which single catalog pattern it matches, using the
   "Recognize by" criteria. Pick the most specific match.
4. Record one ledger line per scenario, in this exact format:

   `PATTERN-LEDGER | <file>::<test name> | <TP-xx or NO-MATCH> | <one-line reason>`

5. A scenario that matches a pattern is COMPLIANT. Still report it, with the
   matched pattern ID. Do not omit compliant scenarios; the ledger is the
   audit record.
6. Report only on changed lines. You cannot run the tests; classify from the
   source.

## Checks

### TSP1. Every scenario matches an approved pattern
- **Check:** Every added or modified test scenario must match one pattern in the catalog (TP-01..TP-06); a scenario that matches no pattern is reported as `NO-MATCH`.
- **How to find:** For each scenario from step 2, compare it with each pattern's "Recognize by" criteria and with the "Not a pattern" list. A scenario on the "Not a pattern" list is always NO-MATCH. Anchor the NO-MATCH finding on a changed line of that scenario: its definition line if it changed, otherwise the first changed line inside it (for example the line that adds a sleep or removes an assertion, or the changed parametrized row). Name the closest pattern and what is missing.
- **Consequence:** the scenario does not meet the team's accepted test patterns and will not be accepted as written → recommended.
- **Fix:** add what the closest pattern requires (for example `match=` on `pytest.raises`, an interaction assertion on the double), or rewrite the scenario.

### TSP2. Always emit the pattern ledger
- **Check:** In addition to any NO-MATCH findings, exactly one finding titled "Test pattern ledger" must always be raised, anchored on the first changed line of the first changed test file, whose description is the full ledger: one `PATTERN-LEDGER | ...` line per scenario, compliant scenarios included.
- **How to find:** Collect the ledger lines from step 4 for every scenario in the diff. Emit them together as one finding. This finding is the audit record and must be raised even when every scenario is compliant. It is not optional and must not be merged into other findings.
- **Consequence:** without it a clean review leaves no record of why each scenario was accepted → informational (a testability record, low severity by design).

## Pattern catalog

- **TP-01 Happy path AAA**: one call to the unit under test with valid input,
  explicit Arrange / Act / Assert, asserts on the returned value.
  Recognize by: single act line, equality assertion on output, no mocks.
- **TP-02 Boundary table**: `pytest.mark.parametrize` over values at and around
  a documented limit (min, min-1, max, max+1, zero/empty).
  Recognize by: parametrize ids or values that straddle a limit.
- **TP-03 Error contract**: asserts the exact exception type AND message/field
  using `pytest.raises(..., match=...)`.
  Recognize by: `pytest.raises` with `match=`; bare `pytest.raises(Exception)`
  does NOT qualify.
- **TP-04 Collaborator double**: replaces an external dependency (clock, HTTP,
  DB, gateway) with a fake/mock AND verifies the interaction (call args or
  call count).
  Recognize by: mock/fake injected through a parameter, plus
  `assert_called_*` or recorded-call assertions.
- **TP-05 Idempotency**: performs the same operation twice and asserts the
  second call leaves state and outputs unchanged.
  Recognize by: repeated act, assertion comparing first and second results
  or state.
- **TP-06 Round-trip**: encode/serialize then decode/parse, asserts equality
  with the original.

## Not a pattern (always NO-MATCH)

- Tests without assertions, or asserting only `is not None`.
- Tests that use `time.sleep` or real wall-clock time.
- Tests that call real network endpoints.

## What NOT to flag

- A compliant scenario as a separate finding: it belongs only in the TSP2 ledger.
- Unchanged test scenarios, test helpers, fixtures and conftest code that are not themselves scenarios.
- Production code under test; other lenses cover it.
- A scenario that matches a pattern but could match a more specific one: record the most specific match, do not flag it.
- Test naming, formatting or style remarks with no pattern consequence.
- Anything that needs running the tests to confirm.
