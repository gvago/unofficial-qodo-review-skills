# Target skeleton for a Qodo review skill

Copy, then replace every `<...>`. Delete sections that do not apply.

````markdown
---
name: <class-level-lens-name>
description: "Use when a PR diff <adds or modifies X: file types and kinds of change>. Answers: <the review question>? Flags <finding 1>, <finding 2 (including <cross-file evidence>)>, <finding 3>. <Findings are reported even when behaviour is correct.> Skip for <out-of-scope diffs>."
license: <licence of the source, or your own>
metadata:
  author: <original author>
  adapted_by: <you>
  source: <url and licence of the source>
  variant: review
  version: <x.y.z>
---

# <Title>

A review lens for one question about the changed code: **<the review
question>** It supplies review criteria; it does not run tools.

## How to apply

1. Run every check below (<P1>–<Pn>) against the changed code. Quote the
   check's **Check** line as the guidance behind each finding and give its ID.
2. Read beyond the hunk when a check says so: open the helpers, callers,
   siblings and configuration it names, including unchanged files.
3. Report only on changed lines. When the evidence lives in an unchanged
   file, anchor the finding on the changed line that depends on it and cite
   the unchanged file and line as evidence.
4. Every finding states its concrete consequence and uses the severity in the
   check's **Consequence** line.
5. You cannot run <build / tests / plan / deploy>. Do not ask for it and do
   not make a finding depend on it.

## Checks

### <P1>. <Short name>
- **Check:** <One sentence with must / must not.>
- **How to find:** <Files to open, patterns to grep, callers/siblings to list, what to compare. Anchor rule if evidence can be in an unchanged file.>
- **Consequence:** <Concrete impact> → <action required | recommended | informational>.
- **Fix:** <Smallest correct change.>

<!-- repeat per check; group under ### headings by category if more than ~8 -->

## <Reference table, if the checks need one (version floors, limits)>

| <Key> | <Value> | <What to flag> |
|---|---|---|

## What NOT to flag

- <Safe lookalike of P1.>
- <Intentional exception for P2.>
- <Case already handled elsewhere.>
- Generic bugs with no check in this skill; the general reviewer covers them.
- Style or naming remarks with no concrete consequence.
- Anything that needs execution to confirm.

## Source and licence

<Attribution, licence, what was adapted.>
````

## Severity wording

| Consequence | Severity |
|---|---|
| Breaks, leaks data or secrets, destroys data or resources, fails at production scale | action required |
| Likely wrong, depends on context, or costs extra work every request | recommended |
| Maintainability, readability, consistency | informational |
