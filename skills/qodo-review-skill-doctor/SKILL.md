---
name: qodo-review-skill-doctor
description: "Use when someone has an existing skill, rule file or checklist (a Claude Code or Cursor skill, an AGENTS.md or CLAUDE.md section, a .cursor/rules file, a PMD/ESLint-style ruleset, or a Qodo review skill that does not produce the right findings) and wants it to work as a Qodo review skill, especially in steering mode. Diagnoses why the skill is skipped, misread or noisy, then rewrites it: a gating description, quotable checks with How to find steps and consequences, changed-line anchoring, exclusions, and a rules-vs-steering recommendation. Not for reviewing a pull request; this is an authoring task run in a coding agent."
license: Apache-2.0
metadata:
  author: gvago
  variant: workflow
  version: 1.0.0
---

# Qodo review skill doctor

Turns an existing skill into a Qodo review skill that a review agent will open,
apply and cite. Run it in a coding agent (Claude Code, Cursor, Qodo Command)
against a skill folder or rule file. The output is a rewritten `SKILL.md`, a
short diagnosis, and a recommendation for rules or steering mode.

The source is usually one of:

- a coding skill written to help an agent *write* code (Claude Code, Cursor,
  Codex skills; `AGENTS.md`/`CLAUDE.md` sections; `.cursor/rules/*.mdc`);
- a linter-style ruleset (PMD, ESLint, Semgrep rule names and messages);
- a team checklist or style guide;
- an existing Qodo review skill whose findings are missing, vague, low
  severity or noisy.

## How a review agent uses a skill

Write for these observable behaviours. They decide whether any of the rewrite
matters.

1. **The description is the gate.** In steering mode the review agent sees
   only each skill's frontmatter `description` at first. It opens the full
   `SKILL.md` only when it can name a specific changed line and a review
   question the skill answers. A description that lists topics or keywords is
   often skipped even when the diff matches them.
2. **Findings must cite guidance.** The agent has to quote the specific
   guidance that led to each finding. A rule that cannot be quoted as one
   sentence produces paraphrased, weakly attributed findings, or none.
3. **Findings sit on changed lines.** Reviews do not report on unchanged code.
   A rule whose evidence lives in an unchanged file is lost unless the skill
   says where to anchor it.
4. **The general reviewer already looks for bugs.** Generic defects (null
   dereference, injection, off-by-one, missing error handling) are found
   without the skill. When both find the same issue, it is reported as a bug
   and the skill becomes supporting evidence. A skill adds findings where it
   carries knowledge the general reviewer lacks: team conventions, platform or
   domain invariants, cross-file patterns, efficiency and maintainability
   rules.
5. **Severity follows the stated consequence.** A rule with no consequence
   tends to be reported at the lowest level, or dropped.
6. **The agent can read the repository but cannot run anything.** It can open
   files, list folders and search. It cannot run a build, tests, a linter, a
   formatter or a plan/deploy.

## Procedure

### 1. Read the source and classify every item

Read the whole source, including referenced files. Put every rule, paragraph
and example into one bucket:

| Bucket | What it looks like | What happens to it |
|---|---|---|
| Checkable rule | "No SOQL inside loops", "rename needs a `moved` block" | Becomes a check (step 4) |
| Procedure / judgement | "Before approving a migration, confirm the rollback path" | Becomes a check with How to find steps; steering-mode material |
| Generation guidance | "When writing a module, start with `variables.tf`" | Drop, or invert into a check only if a diff can visibly violate it |
| Tool instruction | "Run `terraform validate`", "use the MCP tool X" | Drop. Keep only the defect the tool would catch, as a check |
| Background knowledge | Version tables, limits, API semantics | Keep as a compact table the checks point to |
| Generic defect | "Check for null pointers", "avoid SQL injection" | Drop or keep one line; the general reviewer covers it (see step 6) |
| Narrative / marketing | History, motivation, claims about accuracy | Drop |

Record the counts. They go in the diagnosis.

### 2. Choose rules or steering mode

| Fits **rules mode** | Fits **steering mode** |
|---|---|
| Atomic, mandatory policies: one detectable violation each | Conditional guidance: applies only to some diffs |
| Same verdict for every reviewer | Needs judgement, context or reading other files |
| "Every public endpoint has an auth decorator" | "When a fix touches one handler, check its siblings" |
| Flat lists with no procedure | Procedures, decision tables, How to find steps |

In rules mode the skill is split into individual rules and each is checked on
its own; procedures, exclusions and cross-rule context are lost. In steering
mode the whole `SKILL.md` is handed to the review agent, which decides whether
to consult it. Mixed sources can be split: atomic policies into one rules-mode
skill, conditional guidance into a steering skill. Recommend one mode per
output skill and say why.

### 3. Write the description (the gate)

One line, double-quoted YAML, under about 900 characters. It must contain, in
this order:

1. **When it applies**: the kind of diff, by file type *and* by kind of change
   ("adds or modifies Terraform resources, modules, backends or variables").
2. **The review question** it answers, phrased as a question.
3. **What it flags**: the concrete findings, in the reviewer's words.
4. **Cross-file evidence** it uses, if any ("including helpers the changed
   code calls", "the version floor declared in an unchanged file").
5. **Correct-behaviour findings**: if findings are valid even when the code
   works ("reported even when behaviour is correct"), say so.
6. **When to skip**: diffs that look related but are out of scope.

Rules:

- Quote the value. Unquoted colons break YAML; folded (`>`) or multi-line
  descriptions can be dropped by the skill loader.
- Validate with `yaml.safe_load` (or `scripts/lint_review_skill.py`).
- Do not rely on keyword overlap. "Terraform, state, secrets, versions" is a
  topic list; "Answers: will this change destroy, leak or fail to plan?" is a
  question the agent can match to a changed line.

Weak: `"Use for Apex code. Covers governor limits, security, triggers."`

Strong: `"Use when a PR diff adds or modifies Salesforce Apex classes, triggers or SOQL. Answers: will this change hit a governor limit on a 200-record batch, bypass record or field access, or break when deployed to another org? Flags SOQL, DML or callouts reached from inside a loop (including through helpers the loop calls), ... Skip for metadata-only, LWC-only and test-data-only diffs."`

### 4. Rewrite each rule as a quotable check

Give every rule an ID (prefix from the skill name: `TF3`, `APX5`, `L2`) and
four parts:

```markdown
### APX1. SOQL or DML reached from inside a loop
- **Check:** A loop or trigger body must not execute a SOQL query, SOSL search or DML statement per iteration, directly or through a method it calls.
- **How to find:** For each changed `for`/`while` loop and each trigger handler, list every method called in the body and open it, including unchanged classes; a query or DML anywhere on that path is a finding. Name the helper file and line.
- **Consequence:** fails with a limit exception once a batch exceeds 100 queries / 150 DML statements → action required.
- **Fix:** collect IDs first, query once with `IN :ids` into a `Map`, look up inside the loop; collect records and run one DML after the loop.
```

- **Check** is one sentence the reviewer can quote verbatim as the reason for
  the finding. Use "must"/"must not". No examples, no hedging, no "consider".
- **How to find** is a search procedure, not a definition: which files to
  open, what to grep for, which callers or siblings to list, what to compare.
  Vague rules ("re-implements an existing helper") become reliable once they
  say where to look ("read the exports of `utils/`, `lib/`, `shared/` and name
  the matching helper").
- **Consequence** names the concrete impact and the severity: *action
  required* (breaks, leaks, destroys, fails at scale), *recommended* (likely
  wrong, depends on context), *informational* (maintainability). Without it,
  severity defaults low.
- **Fix** is the smallest change; optional when obvious.
- A pattern you keep seeing in real reviews but the source never names will
  not be found reliably. Add it as its own check.
- Keep background tables (version floors, limits) and point checks at them.

### 5. Anchor on changed lines

For every check whose evidence can live in an unchanged file, add the anchor
rule to its How to find step: *"Anchor the finding on the changed line that
\<introduces the call / applies the fix / uses the feature\>; cite the
unchanged file and line as evidence."* Name those cross-file cases in the
description (step 3, item 4). Typical cases:

- a changed call into an unchanged helper that does the expensive or unsafe
  thing;
- a fix applied to one path while an unchanged sibling keeps the old code;
- a feature used in a changed file while the constraint (version floor,
  config, schema) is declared in an unchanged file;
- new code that duplicates an existing, unchanged utility.

Remove any "only look at the diff" or "judge from the changed lines alone"
wording from the source: it stops the agent from collecting the evidence.
Keep "report only on changed lines".

### 6. Separate skill findings from general bug findings

For each check, ask: would a strong general reviewer flag this without the
skill?

- **Yes** (injection, null dereference, plaintext password in code): keep it
  short or drop it. If kept, it will mostly appear as a bug with the skill as
  supporting evidence; that is fine, but it is not where the skill adds value.
- **No** (platform limits, version floors, team conventions, cross-file
  patterns, efficiency, identity/lifecycle rules): this is the core of the
  skill. Give these the most detailed How to find steps.

State explicitly when findings stand even if behaviour is correct (efficiency,
convention, maintainability checks), in the body and in the description.

### 7. Write "What NOT to flag"

This section carries most of the precision. Be generous. For each check list
the lookalikes that are fine: the safe variant of the pattern, the intentional
exception, the case already handled elsewhere (a shared middleware, a bulk
helper already used, a guard upstream). Add a general line: findings without a
check ID from this skill, style-only remarks, and anything needing execution to
confirm belong elsewhere.

### 8. Assemble and lint

Use `references/target-template.md` as the skeleton. Then:

- Keep the skill self-contained: the review agent should not need the
  references to apply a check. References are for depth, read on demand.
- Keep evaluation material **out of the skill folder**: expected findings,
  fixtures labelled "buggy"/"fixed", scoring notes, past review outputs. Put
  them in a separate author-side folder. They leak answers into the reviewer.
- Keep attribution and licence lines from the source. Do not add accuracy
  or performance claims.
- Run `python3 scripts/lint_review_skill.py path/to/SKILL.md`. It checks the
  frontmatter, description shape, check structure and leaked evaluation files.
  Fix every error; read every warning.

### 9. Report

Return to the user:

1. **Diagnosis**: why the source under-performs, as a short list mapped to the
   behaviours above (no gate, keyword-list description, unquotable rules, no
   search steps, diff-only wording, generic-bug overlap, no consequence, no
   exclusions, wrong mode, leaked eval files).
2. **Bucket counts** from step 1, and what was dropped and why.
3. **Mode recommendation** with reason; if split, which checks go where.
4. **The rewritten `SKILL.md`** (and moved/removed files).
5. **A test plan** (next section), filled in for this skill.

## Proving the rewrite helps

A rewrite is a hypothesis until the reviews change. To test it:

1. **Two repositories with identical code and identical review
   configuration**, differing only in the skill version (original vs rewrite).
   A third, without the skill, shows what the general reviewer finds alone.
   Import each skill, set it to steering, and scope it to its own repository
   only.
2. **Fixtures**: one change that contains the planted problems and a clean
   twin that makes the same feature change correctly. Make the base code clean
   so the general reviewer has nothing real to find there. Strip every hint
   comment. For efficiency or convention checks, run both twins and confirm
   they behave the same, so any "bug" reported on the planted change is noise.
3. **Repetitions**: open several fresh pull requests per arm (for example
   three of the planted change and one or two of the clean twin), each from
   its own branch, with identical titles and descriptions.
4. **Scoring**: for each planted item and run, record whether it was found,
   whether the finding cites the skill, and its severity. Adjudicate every
   other finding as valid or false positive. Count skill-cited findings on
   the clean twin as false positives unless they are real.

Keep the planted-item list and scores outside the reviewed repositories.

## What this skill does not do

- It does not review pull requests.
- It does not change Qodo settings or import skills; it tells the user what
  to configure.
- It does not guarantee the rewritten skill finds every case. The output is a
  starting point to tune against the team's real pull requests.
