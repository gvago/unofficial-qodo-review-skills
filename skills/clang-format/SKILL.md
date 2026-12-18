---
name: clang-format
description: "Use when a PR diff adds or changes C or C++ lines (.c, .h, .cc, .cpp, .hpp) or the repository's .clang-format, including formatting-only changes. Answers: does each changed line follow the repository's committed .clang-format? Flags function, class or namespace braces on the wrong line, lines over the column limit, wrong indentation or continuation width, spaces where tabs are required, indented case or goto labels, a missing final newline, wrong spacing before parentheses, reordered includes, reflowed whitespace-sensitive macros, and loop or check macros missing from ForEachMacros/IfMacros, citing the committed .clang-format line even when that file is unchanged. Findings stand even when the code compiles and behaves correctly. Skip for diffs with no C/C++ changes, generated, vendored or clang-format-ignored files, clang-format off/on regions, and semantic (correctness, safety, API) concerns."
license: MIT
metadata:
  author: Jamie-BitFlight
  adapted_by: restructured for steering by gvago
  source: https://github.com/Jamie-BitFlight/claude_skills/tree/main/plugins/clang-format/skills/clang-format (MIT)
  variant: review
  version: 2.0.0
---

# clang-format

A review lens for one question about changed C and C++ code: **does each
changed line follow the repository's committed `.clang-format`?** It reviews
from the unified diff and the committed policy. It is an LLM review lens, not
a formatter execution workflow.

Rules mode suits this skill: its checks are atomic and mandatory; use steering only if you want the reviewer to apply the exclusions and context.

The CF-* checks below map one repository's `.clang-format` (a Zephyr-style,
Linux-brace, tab-indented configuration). They are a starting point: for
another repository, re-map each ID to the committed file's lines (see
"Using this skill as a template").

## Boundaries

- Formatting review covers layout and clang-format behavior only. Do not report correctness, safety, security, API, or architecture findings unless the user separately asks for semantic review.
- Read the changed file and the repository's `.clang-format` before judging style. The project configuration is authoritative over bundled templates.
- Do not replace an existing project configuration with a template unless explicitly requested.
- Do not run tools or claim that a formatter was executed. Review only changed lines and the context needed to establish the rule violation.
- Preserve generated, vendored, excluded, or intentionally unformatted code. Check `.clang-format-ignore` and local project guidance.
- Treat bundled templates and integrations as reference material, not evidence that a changed line is invalid.

## How to apply

1. Read the repository's committed `.clang-format` (root, or the nearest one
   above the changed file) and `.clang-format-ignore`, even when unchanged.
   If a committed value differs from the one quoted in a check, the committed
   file wins: quote the committed line and judge against it.
2. Run every check below (CF-001 to CF-013) against the changed C/C++ lines.
   Quote the check's **Check** line and the exact configuration line as the
   guidance behind each finding, and give its ID.
3. Report only on changed lines. The configuration evidence lives in
   `.clang-format`, usually unchanged: anchor the finding on the changed
   source line and cite the `.clang-format` file and line as evidence.
4. Every finding must include all of these fields:
   - `Rule ID`: the stable ID from the checks below, such as `CF-001`.
   - `Rule text`: the exact configuration line or rule text quoted in the check.
   - `Evidence`: changed file path and changed line. Never invent a line number.
   - `Reason`: why the changed text violates that rule.
   - `Fix`: the smallest source change that restores compliance.
   If no Rule ID and exact Rule text can be established, do not report a clang-format rule violation.
5. Formatting findings are informational unless the check says otherwise.
   Keep them separate from semantic review findings.
6. You cannot run `clang-format`, `git clang-format` or a build. Do not ask
   for it, do not claim it ran, and do not make a finding depend on it.

## Checks

These IDs are a local review adaptation because the source `.clang-format`
has no rule IDs. The quoted configuration text is the source rule text and
must be preserved in findings.

### CF-001: `BreakBeforeBraces: Linux`
- **Check:** An opening brace of a function definition, class definition or namespace must go on the next line, and an opening brace of an `if`, `for`, `while`, `do`, `switch`, `struct`, `union` or `enum` must stay on the same line.
- **How to find:** For each changed line containing `{`, identify what the brace opens. A function, class or namespace whose `{` ends the opening line, or a control statement whose `{` stands alone on the next line, is a finding. If the committed config sets `BraceWrapping` overrides, they win.
- **Consequence:** layout differs from what the formatter will produce; CI format checks or the next `clang-format` run will rewrite the line → informational.
- **Fix:** move the brace to the next line (definitions, types, namespaces) or back onto the statement line (control statements).
- Semantics: function, type, and namespace opening braces go on the next line. Control-statement braces stay on the same line. Never report an attached `if`, `for`, `while`, or `switch` brace as a CF-001 violation.
- "Type" in the semantics line means class definitions: clang-format's `Linux` style keeps `struct`, `union` and `enum` braces attached.

### CF-002: `ColumnLimit: 100`
- **Check:** A changed line must not exceed 100 columns, counting each tab as the configured tab width (8 unless `TabWidth` says otherwise).
- **How to find:** Measure each changed line, expanding leading tabs to the next multiple of the tab width. Lines over 100 columns are findings unless the excess is a single token clang-format cannot break (a long string literal it does not split, a URL in a comment, an `#include` path).
- **Consequence:** the formatter will rewrap the line; reviewers on narrow terminals lose content → informational.
- **Fix:** break after an operator or comma, or at a parameter boundary, keeping the continuation rules (CF-003, CF-010).

### CF-003: `ContinuationIndentWidth: 8`
- **Check:** A wrapped continuation line that is not aligned to an open bracket must be indented 8 columns beyond the start of the statement it continues.
- **How to find:** For each changed line that continues the previous statement (the previous line ends without `;`, `{` or `}`), compare its indentation with the statement's first line. Before flagging, read the committed `AlignAfterOpenBracket`: a continuation aligned to the column after an open parenthesis is correct when alignment is enabled.
- **Consequence:** layout differs from formatter output → informational.
- **Fix:** indent the continuation one tab (8 columns) beyond the statement start, or align it to the open bracket.

### CF-004: `IndentCaseLabels: false`
- **Check:** `case` and `default` labels must be at the same indentation as their `switch` statement, not indented one level further.
- **How to find:** For each changed `case`/`default` line, find the enclosing `switch` line and compare indentation.
- **Consequence:** layout differs from formatter output → informational.
- **Fix:** outdent the label to the `switch` column; the statements under it stay one level in.

### CF-005: `IndentGotoLabels: false`
- **Check:** A `goto` label must start at column 0, not at the indentation of the surrounding code.
- **How to find:** Grep changed lines for an identifier followed by `:` alone on a line (`out:`, `err_free:`) inside a function body; check for leading whitespace. Do not confuse with `case` labels or bit-field declarations.
- **Consequence:** layout differs from formatter output → informational.
- **Fix:** remove the leading whitespace before the label.

### CF-006: `IndentWidth: 8`
- **Check:** Each block nesting level must add exactly 8 columns of indentation.
- **How to find:** For each changed line inside a block, compare its indentation with the line that opened the block (after expanding tabs). A difference other than 8 columns per level, not explained by continuation (CF-003) or alignment, is a finding.
- **Consequence:** layout differs from formatter output → informational.
- **Fix:** indent by one tab per nesting level.

### CF-007: `InsertNewlineAtEOF: true`
- **Check:** A changed or added file must end with a newline.
- **How to find:** Look for `\ No newline at end of file` after the last added line of a file in the diff.
- **Consequence:** the formatter adds the newline; tools that concatenate or diff the file misbehave → informational.
- **Fix:** add a trailing newline.

### CF-008: `SpaceBeforeParens: ControlStatementsExceptControlMacros`
- **Check:** There must be one space between `if`, `for`, `while`, `switch` and their opening parenthesis, and no space between a function name, a function-like macro, or a macro listed in `ForEachMacros`/`IfMacros` and its opening parenthesis.
- **How to find:** Grep changed lines for control keywords directly followed by `(` (missing space) and for identifiers followed by ` (` in calls, declarations and macro invocations (extra space). Check the committed `ForEachMacros` and `IfMacros` lists before deciding how a macro invocation should look.
- **Consequence:** layout differs from formatter output → informational.
- **Fix:** add or remove the single space.

### CF-009: `SortIncludes: Never`
- **Check:** Include order must not be reported as a formatting defect: with `SortIncludes: Never` clang-format leaves `#include` order to the author, so neither unsorted nor deliberately reordered includes violate the configuration.
- **How to find:** In changed include blocks, check only the formatting of each `#include` line (one directive per line, a single space after `#include`). Do not compare the order with the previous order or with sorted order.
- **Consequence:** a malformed `#include` line differs from formatter output → informational. Order changes produce no finding from this check.
- **Fix:** reformat the directive; leave the order as the author chose it.

### CF-010: `UseTab: ForContinuationAndIndentation`
- **Check:** Leading indentation and continuation indentation must use tabs; spaces in leading whitespace are allowed only as alignment padding after the tabs.
- **How to find:** Inspect the leading whitespace of each changed line. Leading spaces that make up a full indentation level (8 or more spaces, or spaces before a tab) are findings.
- **Consequence:** layout differs from formatter output and mixes indentation styles in one file → informational.
- **Fix:** replace each 8 columns of leading spaces with a tab.

### CF-011: `ForEachMacros` includes the project macro being reviewed
- **Check:** A changed loop written with a for-each style macro must use a macro listed in `ForEachMacros`, and must be laid out like a `for` statement (brace on the same line, body indented one level, no space before the parenthesis).
- **How to find:** For each changed invocation of a macro used as a loop header (`SYS_SLIST_FOR_EACH_NODE(...) {`, `*_FOREACH*`, `*_FOR_EACH*`), check that its name appears in the committed `ForEachMacros` list, and check its brace and body layout. When a configuration change adds a loop macro, check the new entry is spelled exactly as the macro.
- **Consequence:** an unlisted loop macro is formatted as a function call followed by a block, which mangles its layout → informational.
- **Fix:** add the macro to `ForEachMacros`, or format the invocation like a `for` statement.

### CF-012: `IfMacros` includes `CHECKIF`
- **Check:** A changed `CHECKIF(...)` must be laid out like an `if` statement (brace on the same line, body indented one level, no space before the parenthesis).
- **How to find:** Grep changed lines for `CHECKIF`; check the brace position, body indentation and spacing. When a configuration change touches `IfMacros`, check `CHECKIF` stays listed.
- **Consequence:** layout differs from formatter output → informational.
- **Fix:** format the invocation like an `if` statement.

### CF-013: `WhitespaceSensitiveMacros` includes the project's preprocessing macros
- **Check:** Whitespace inside the arguments of `COND_CODE_0`, `COND_CODE_1`, `IF_DISABLED`, `IF_ENABLED`, `LISTIFY`, `STRINGIFY`, `Z_STRINGIFY` and `DT_FOREACH_PROP_ELEM_SEP` must be left as written, and a configuration change must keep these macros listed in `WhitespaceSensitiveMacros`.
- **How to find:** For changed invocations of these macros, compare removed and added lines: a whitespace-only change inside the arguments is a finding. When the configuration changes, check that every one of these macros is still listed.
- **Consequence:** whitespace changes inside these macros can change the expanded tokens or the stringified text → recommended.
- **Fix:** restore the original argument whitespace; keep the macro in the list.

Do not infer a formatting violation solely from a generic preference. Cite one of these IDs and its exact text.

## What NOT to flag

- An attached `if`, `for`, `while`, or `switch` brace under CF-001, or an attached `struct`, `union` or `enum` brace; only function, class and namespace braces go on the next line.
- Lines inside `// clang-format off` / `// clang-format on` regions. Do not remove the markers or treat intentionally preserved layout inside them as a formatting defect.
- Generated, vendored or excluded paths (`.clang-format-ignore`, third-party directories).
- Unsorted `#include` blocks (CF-009): order is intentionally preserved.
- Internal whitespace in the arguments of `WhitespaceSensitiveMacros` (CF-013).
- A continuation aligned to an open bracket when the committed config enables bracket alignment (CF-003).
- Unchanged lines, even when they do not match the configuration. Do not propose repository-wide reformatting.
- A difference from a bundled template under `assets/configs/`: templates are reference material, not evidence.
- A candidate the diff does not show clearly (whitespace collapsed by the diff view, tabs rendered as spaces): do not claim it is confirmed.
- Semantic C concerns (correctness, safety, API, architecture): route them to the appropriate semantic review skill instead of attaching them to clang-format findings.
- Anything that needs running `clang-format` to confirm.

## Other requests (outside PR review)

The skill also covers configuration work run in a coding agent. None of these
run tools or claim execution.

1. Existing configuration analysis or formatting-only review:
   - Read the authoritative config and the changed diff.
   - Match the changed line to a check above.
   - Report only violations that can be proven from the diff and rule text.
2. New configuration:
   - Confirm no authoritative project config already exists.
   - Select the closest file under `assets/configs/`, then make minimal overrides.
   - Validate the proposed config change by reasoning through representative changed constructs. Do not claim execution.
3. Configuration change:
   - Read the current config and identify the smallest option change.
   - Check version compatibility in `references/complete/clang-format-style-options.md`.
   - Compare the changed construct with the configured rule. Do not propose repository-wide reformatting.
4. Troubleshooting:
   - State that runtime confirmation is outside this skill. Use the configured option and changed code as evidence.
   - Consult `references/cli-usage.md` and the relevant option guide only for interpretation.
5. Editor or git integration:
   - Review examples under `assets/integrations/`.
   - Adapt them to the repository instead of installing or copying them blindly.

Repository-specific guidance for configuration work:

- The repository's `.clang-format` is authoritative for reviewed C and C++ files. Inspect it rather than substituting `assets/configs/linux-kernel.clang-format` or another generic template.
- For macro-heavy C, include representative headers and source files with `ForEachMacros`, `IfMacros`, `AttributeMacros`, and `WhitespaceSensitiveMacros` behavior when validating configuration changes.
- Validate a focused change on representative files and inspect the diff for macro damage, preprocessor movement, include changes, and excessive churn.

## Option navigation

- Alignment: `references/01-alignment.md`
- Line breaking and wrapping: `references/02-breaking.md`
- Braces: `references/03-braces.md`
- Indentation: `references/04-indentation.md`
- Spacing: `references/05-spacing.md`
- Include handling: `references/06-includes.md`
- Language-specific behavior: `references/07-languages.md`
- Comments: `references/08-comments.md`
- Penalties and advanced options: `references/09-advanced.md`
- Working examples: `references/quick-reference.md`
- CLI details: `references/cli-usage.md`
- Complete CLI reference: `references/complete/clang-format-cli.md`
- Complete style-options reference: `references/complete/clang-format-style-options.md`

## Bundled resources

Seven configuration examples are under `assets/configs/`:

- `assets/configs/google-cpp-modified.clang-format`
- `assets/configs/linux-kernel.clang-format`
- `assets/configs/microsoft-visual-studio.clang-format`
- `assets/configs/modern-cpp17-20.clang-format`
- `assets/configs/compact-dense.clang-format`
- `assets/configs/readable-spacious.clang-format`
- `assets/configs/multi-language.clang-format`

Integration examples are:

- `assets/integrations/pre-commit`
- `assets/integrations/vimrc-clang-format.vim`
- `assets/integrations/emacs-clang-format.el`

## Using this skill as a template

For another repository, keep the structure and replace the checks: one CF-*
check per option in the committed `.clang-format` that a diff can visibly
violate, each quoting the exact configuration line, with **How to find** steps
and a **Consequence**. Keep the finding fields, the "What NOT to flag" list
and the no-execution rule.

## Source and licence

Adapted from the clang-format skill by Jamie-BitFlight
(https://github.com/Jamie-BitFlight/claude_skills/tree/main/plugins/clang-format/skills/clang-format,
MIT). The original configuration and tooling workflow was converted into a
diff-only review lens. Bundled reference and template files are reproduced
under the upstream MIT license.
