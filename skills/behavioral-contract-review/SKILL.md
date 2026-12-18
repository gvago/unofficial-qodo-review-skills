---
name: behavioral-contract-review
description: "Use when a PR diff changes lifecycle or state transitions, destructive or bulk operations, calls into existing repository helpers or APIs, tests, or prose documentation that describes behavior, including docs-only changes. Answers: does this change break a behavioral contract that the rest of the repository relies on? Flags transitions that delete resources the contract keeps, delete or update predicates that lose tenant, environment or ownership scope, preconditions checked at plan time but not at the effect, shared-helper replacements that diverge on a concrete input, API calls that break parameter, unit or return contracts (read from the unchanged declaration and sibling callers), tests that stop guarding a behavior, sleep-only synchronization, non-discriminating assertions, and code that contradicts current prose docs. Skip formatting-only changes with no semantic impact."
license: Apache-2.0
metadata:
  author: gvago
  variant: review
  version: 2.0.0
---

# Behavioral contract review

A review lens for one question about the changed code: **does this change break
a behavioral contract that the rest of the repository relies on?** It targets
behavioral gaps that can look correct within one diff hunk. It supplies review
criteria; it does not provision tools, execute tests, or guarantee that an
unavailable dependency can be inspected.

## How to apply

1. Run every check below (BCL1–BCL3, BCC1–BCC2, BCT1–BCT3, BCD1–BCD2) against
   the changed code. Apply all relevant checks, not just the first one that
   yields a finding, and do not cap findings at one per section. Quote the
   check's **Check** line as the guidance behind each finding and give its ID.
2. Read beyond the hunk. Use repository source, callers, tests and
   documentation as evidence: open the callee, the existing helper, the
   downstream phase and the prose that describes the behavior, including
   unchanged files.
3. Report only on changed lines. Anchor each finding on an added or removed
   line that causes it, including a removed guard or test or a changed prose
   claim. When the evidence lives in an unchanged file, cite that file and line
   as evidence.
4. Every finding states its concrete consequence and uses the severity in the
   check's **Consequence** line, calibrated to the actual consequence (see
   Severity and boundaries).
5. You cannot run tests, services or mutation tools. Do not ask for it and do
   not make a finding depend on it.

## Evidence contract

For each changed behavior, identify its inputs, caller, preconditions, side
effects and observable result. Read the relevant existing helper and
downstream phase before judging their contracts. A PR description or comment is
a claim to verify, not proof of safety.

Report only a defect introduced or activated by the change. Anchor the finding
on an added or removed line that causes it, including a removed guard/test or a
changed prose claim. Cite the precise check below, the triggering condition,
the consequence and supporting source locations. Never fabricate a line,
requirement, runtime result or skill attribution. Missing context is
uncertainty, not proof of a bug.

## Checks

### Lifecycle and destructive effects

### BCL1. Preserve transition invariants (BC-L1 in 1.x)
- **Check:** A metadata-only transition (pause, archive, disable, detach) must not invoke irreversible resource deletion when the established contract retains the resource for resumption, rollback or another owner.
- **How to find:** For each changed transition, open every callee it reaches and read what each actually does, including unchanged helpers; check the state left on failures. Read the resume/rollback path or other owners to establish the retention contract. Flag a concrete lost resource, invalid intermediate state, duplicate effect or broken recovery, not an operation's name alone. Anchor on the changed call; cite the callee's file and line.
- **Consequence:** a resource the contract keeps is destroyed or left unrecoverable → action required.
- **Fix:** call the metadata-only operation the contract provides, or keep the resource and record the state change only.

### BCL2. Preserve destructive scope (BC-L2 in 1.x)
- **Check:** Delete, cleanup and bulk-update predicates must retain the environment, tenant, namespace and ownership boundaries required by their callers and data model.
- **How to find:** Trace each changed selector through to the final side-effecting API, including unchanged query builders and clients. Compare it with the data model and sibling callers that pass the boundary. A unique-looking name is not proof of global uniqueness. State which out-of-scope resource can be changed and the reachable request that does so.
- **Consequence:** an operation can change or delete another tenant's, environment's or owner's data → action required.
- **Fix:** restore the boundary predicate at the effect.

### BCL3. Enforce mutable preconditions at the effect (BC-L3 in 1.x)
- **Check:** Conditions checked during plan/preview/validation must still protect the later apply/execute/retry path when persisted state or caller identity can change between phases.
- **How to find:** For each changed plan/apply or validate/execute pair, list what the first phase checks and whether the second phase re-checks it. An equivalent atomic predicate, lock, version check or immutable capability is sufficient. Name the specific bypass or stale plan that can reach the effect, and the second entry point or interleaving that makes it reachable.
- **Consequence:** a stale or bypassed precondition lets a forbidden effect run → action required when the effect is destructive or crosses a boundary, otherwise recommended.
- **Fix:** re-check the condition atomically at the effect.

### Consistency with repository behavior

### BCC1. Preserve shared-helper semantics (BC-C1 in 1.x)
- **Check:** Replacement or reimplementation of existing parsing, normalization, validation or request logic must preserve the established contract used by sibling callers.
- **How to find:** For each new parse/normalize/validate/request block, search the repository for the existing helper that does the same job and read it, even when unchanged. Identify a concrete input for which the changed path diverges incorrectly, including missing validation. Anchor on the changed code; cite the helper's file and line.
- **Consequence:** the changed path accepts, rejects or transforms a concrete input differently from the established helper's contract (even if another caller already shares the same divergence) → action required for a serious reachable correctness defect, otherwise recommended.
- **Fix:** call the existing helper, or match its behavior for the divergent input.

### BCC2. Respect the actual API contract (BC-C2 in 1.x)
- **Check:** Calls to existing repository APIs must preserve parameter meaning, units, defaults, return shape, exception behavior and ownership.
- **How to find:** For each changed call into an existing API, open its declaration and an existing correct call, not just the symbol name. Compare argument meaning and units (seconds vs milliseconds, relative vs absolute), defaults, return shape and raised errors. Flag the observable mismatch on a reachable path. Anchor on the changed call; cite the declaration.
- **Consequence:** the call does something other than the caller intends on a reachable path → action required for a serious reachable correctness defect, otherwise recommended.

### Effective tests

### BCT1. Do not silently disable regression protection (BC-T1 in 1.x)
- **Check:** Added skip/disable/xfail markers, narrowed discovery, early returns and swallowed failures must not make an existing required behavior untested or turn unexpected failures into success.
- **How to find:** Look for added skip/xfail/disable markers, changed test discovery globs or config, early `return` in tests, and broad `try`/`except`/`catch` around assertions. Name the lost scenario and the regression that now passes unnoticed.
- **Consequence:** a regression in the lost scenario ships without a failing test → recommended.

### BCT2. Synchronize on completion, not elapsed guesses (BC-T2 in 1.x)
- **Check:** A fixed real sleep must not be the only synchronization before asserting on asynchronous work whose completion is not bounded by that sleep.
- **How to find:** For each added or changed sleep in a test, trace the producer of the awaited work and show the schedule where the assertion races. Prefer events, awaited tasks or bounded condition waits.
- **Consequence:** the test passes or fails by timing → recommended.
- **Fix:** wait on the completion signal or a bounded condition.

### BCT3. Assertions must discriminate success from failure (BC-T3 in 1.x)
- **Check:** A new or weakened assertion must fail for the defect it claims to guard.
- **How to find:** For each new or changed assertion, mentally substitute a broken result or an omitted effect and check whether the test would reject it; do not claim this was an executed mutation test. Judge the scenario the test actually claims, not every requirement of the entire component. Flag self-comparisons, constant truths, assertions on uncalled mocks or input values rather than effects, and equality against the same mutated object when the intended state change is never checked. Show a wrong result or omitted effect that still passes.
- **Consequence:** the test passes for the defect it claims to catch → recommended.

### Prose documentation and behavior

### BCD1. Keep behavioral claims consistent (BC-D1 in 1.x)
- **Check:** Changed code and affected current prose documentation must agree on defaults, units, scope, conditions, exclusions, ordering, retries, side effects and guarantees.
- **How to find:** Search the repository's prose (README, docs, docstrings) for the changed behavior. Follow the behavior beyond the named function: qualifiers such as 'only', 'unless', 'before', 'after', 'all' and 'never' carry contracts even when identifiers remain unchanged. Cite the exact prose claim and the implementation branch contradicting it. Check both code-changing and docs-only changes; anchor on the changed code or the changed prose line, and cite the unchanged side.
- **Consequence:** readers rely on a materially misleading current behavior claim → recommended.

### BCD2. Resolve intent before prescribing a fix (BC-D2 in 1.x)
- **Check:** When a documented behavior and implementation disagree, a finding must not prescribe which side changes unless explicit requirements, callers or tests establish it.
- **How to find:** Read requirements, callers and tests that depend on the behavior. Do not automatically treat docs as authoritative or require reverting a deliberate, consistently updated behavior. If the direction is unresolved, report the evidenced mismatch without inventing product intent.
- **Consequence:** governs the Fix of a BCD1 finding; severity follows BCD1 → recommended.

## Review sequence

1. Map changed operations and their callers; trace lifecycle transitions and side-effect scope through every affected phase.
2. Compare existing helpers and sibling API usage against concrete inputs on the changed path.
3. Inspect changed test discovery, synchronization and assertions. Mentally substitute a broken result and check whether the test would reject it. Do not claim this was an executed mutation test.
4. Locate prose discussing the changed behavior. Compare its conditions, scope, ordering and exceptions with source, including when only documentation changed.
5. Apply the evidence contract and false-positive exclusions before emitting each finding. Do not emit a compliant-case ledger as a defect, and do not cap findings at one per section.

## Severity and boundaries

Use **action required** for proven destructive loss, cross-boundary changes or a serious reachable correctness defect. Use **recommended** for ineffective regression protection, demonstrated nondeterministic tests or a materially misleading current behavior claim. Calibrate to the actual consequence; a check ID does not prescribe severity on its own. Group only findings with the same root cause, keeping distinct affected paths explicit.

## What NOT to flag

- Pre-existing unrelated issues, hypothetical requirements, unreachable failure paths.
- BCL1: an operation's name alone; an archive that the contract says deletes; legitimate permanent deletion. Do not assume an archive operation necessarily retains data without checking its contract.
- BCL2: a predicate whose boundary is applied downstream (scoped client, scoped query builder) on the path to the effect.
- BCL3: an effect guarded by an equivalent atomic predicate, lock, version check or immutable capability; invented concurrency when no interleaving or second entry point is possible.
- BCC1: duplicated code that is behaviorally equivalent; helper reuse for its own sake.
- BCC2: a different but supported invocation (for example an absolute deadline where the API accepts one).
- BCT1: a documented platform constraint or an explicit, justified quarantine with replacement coverage; missing tests for every line.
- BCT2: fake-clock advancement, rate-limit/backoff behavior under test and intentional timeout tests. Do not assume sleep duration alone proves a race.
- BCT3: the absence of an additional negative, ordering or boundary test; exception assertions, snapshot tests and test-runner/framework-owned assertions, which can be substantive without a literal assert statement.
- BCD1/BCD2: stylistic documentation edits; historical release notes, version-scoped migration guidance, illustrative pseudocode and documentation for another mode, which are not current promises for this path; a coordinated code-and-documentation update.
- A compliant-case ledger emitted as a defect.
- Generic bugs with no check in this skill, style-only remarks, and anything that needs execution to confirm.

## Adoption

Copy this folder to a skill directory supported by your Qodo deployment. Configure it as an active review-steering skill scoped to the target repository, and verify that a real review consults it. A discovered catalog entry or a zero-findings review alone does not prove execution. Review scope and file-exclusion configuration still control whether a change is reviewed; the skill cannot override a skipped review.

Author-side evaluation material for this lens lives outside the skill folder, under `evaluations/behavioral-contract-review/` in this repository; do not copy it into the repository being reviewed. Repository-specific invariants still need to be available in source or review context. This lens is a starting point: adjust these checks to your codebase through normal human-reviewed changes, never during a review run.

## Sourcing

Original community-authored rules, Apache-2.0. This skill is unofficial and is not affiliated with or endorsed by Qodo. It contains no customer code or private product implementation details.
