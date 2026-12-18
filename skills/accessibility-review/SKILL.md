---
name: accessibility-review
description: "Use when a PR diff adds or modifies user-facing UI code: HTML, JSX/TSX, Vue/Svelte/Angular templates, CSS, or mobile view code. Answers: does this change break a WCAG 2.2 AA success criterion that can be checked from source? Flags images and icon-only controls with no accessible name, clickable divs with no role, name or keyboard support, removed focus outlines, dialogs with no focus management, placeholder-only labels, color-only errors, autoplaying media, missing page language or title, failing literal color pairs, accessible names that drop the visible label (including a component's existing label in an unchanged file), status messages with no live region, div-built headings or lists, color-only state, vague link text, drag-only actions, small targets, and context changes on input. Skip for diffs with no user-facing UI code (backend, docs, config, build scripts)."
license: Apache-2.0
metadata:
  author: PR Agent Pro Team
  variant: review
  version: 2.0.0
---

# Accessibility (WCAG 2.2 AA) review

A review lens for one question about changed UI code: **does this change break
a WCAG 2.2 Level AA success criterion that can be checked from source?** It
supplies review criteria; it does not render pages or run scanners.

Rules mode suits this skill: its checks are atomic and mandatory; use steering only if you want the reviewer to apply the exclusions and context.

Rule criteria are derived from the W3C Web Content Accessibility Guidelines
2.2 (https://www.w3.org/TR/WCAG22/). The WCAG success criterion cited in each
rule is the authoritative wording; on any difference, WCAG wins and this
skill must be updated in the same change.

The fifteen checks are a starting point. Tune them to your conformance target
and your component library (see "Using this skill as a template").

## What a diff can and cannot prove

This skill checks properties visible in source code. It must NOT claim to
verify rendered-page behavior: actual color contrast after the CSS cascade,
runtime focus order, zoom/reflow behavior, or how a screen reader announces
the result. Those need a runtime scanner (axe-core, Pa11y, SiteImprove,
Lighthouse) and human assistive-technology testing. When a finding depends on
rendered state you cannot see, say so and mark it advisory instead of
inventing a verdict.

For the same reason, this skill never claims to have run a CLI tool (axe,
pa11y, lighthouse, a contrast checker): the review agent evaluates the diff
without executing anything. Every rule below is stated so an LLM can verify
it from source alone.

## How to apply

1. Run every check below (A11Y-1 to A11Y-15) against every changed UI file.
   Do not sample. Quote the check's **Check** line as the guidance behind each
   finding and give its ID and WCAG success criterion.
2. Read beyond the hunk when a check says so: open the component a changed
   element renders, the stylesheet that styles it, the handler it calls, and
   the shared wrapper (`Button`, `Icon`, `Modal`) it uses, including unchanged
   files. A shared component that already supplies the name, role, keyboard
   handling or focus logic satisfies the check.
3. Report only on changed lines. When the evidence lives in an unchanged file
   (a component's visible label, a global `:focus-visible` rule, a modal
   wrapper's focus logic), anchor the finding on the changed line that depends
   on it and cite the unchanged file and line as evidence.
4. For each finding give: the check ID, the WCAG SC, the file and line, the
   quoted **Check** line, the evidence in the code, and a concrete fix (prefer
   the native-HTML fix over an ARIA patch). Use the severity in the check's
   **Consequence** line; a finding that depends on rendered state you cannot
   see is advisory (informational), never a violation.
5. You cannot render the page, run axe/Pa11y/Lighthouse, run a contrast
   checker or use a screen reader. Do not ask for it and do not make a
   finding depend on it.
6. If a check cannot be evaluated for a changed file (binary, generated,
   non-UI), report that explicitly with the reason. An unevaluated check is
   itself a finding, never a silent skip.
7. End with a coverage summary (format below).

## Checks

### A11Y-1: Text alternatives (SC 1.1.1)
- **Check:** Every meaningful image, SVG, canvas, icon-only control and image input added or changed must have a programmatic text alternative, and a purely decorative image must be hidden with `alt=""` or `aria-hidden="true"` rather than given a noisy alt.
- **How to find:** Grep changed lines for `<img`, `<svg`, `<canvas`, `<input type="image"`, icon components (`<Icon`, `<*Icon`, `<i class="fa`) and buttons or links whose only child is an icon. For each, look for `alt`, `aria-label`, `aria-labelledby`, or an SVG `<title>`. If the element is a shared component, open it (including unchanged files) to see whether it forwards a label prop or requires one. Flag alts that are filenames or start with "image of"/"picture of".
- **Consequence:** screen-reader users get no name, or a filename, for content or a control → action required.
- **Fix:** add a short `alt`/`aria-label` describing purpose; use `alt=""` for decoration.
- Objective: Every non-text content element that conveys meaning has a programmatic text alternative.
- Compliant: Meaningful `<img>`, `<svg>`, `<canvas>`, icon buttons, and image inputs carry an accessible name (`alt`, `aria-label`, `aria-labelledby`, `<title>` in SVG). Purely decorative images use `alt=""` or `aria-hidden="true"`.
- Violation: A meaningful image or icon-only control is added or changed with no accessible name, or a decorative image gets a redundant/noisy alt ("image of...", filename).

### A11Y-2: Name, role, value on custom widgets (SC 4.1.2, 1.3.1)
- **Check:** An interactive element must expose its name, role and state programmatically: use the native element (`<button>`, `<a href>`, native inputs) where one fits, and a custom widget must carry the correct ARIA role, an accessible name, and state attributes that the code actually updates.
- **How to find:** Grep changed lines for `onClick`/`@click`/`(click)`/`on:click`/`addEventListener('click'` on `<div>`, `<span>`, `<li>`, `<img>` or other non-interactive elements. For each, check `role`, an accessible name, and keyboard support (A11Y-3). For custom widgets (tabs, menus, accordions, toggles, listboxes), find the state variable that drives the visual change and confirm the same code path sets `aria-expanded`, `aria-selected`, `aria-checked` or `aria-pressed`.
- **Consequence:** assistive technology announces the control as plain text, or announces a stale state → action required.
- **Fix:** replace with the native element; otherwise add `role`, name and the state attribute bound to the same variable.
- Objective: Interactive elements expose their name, role, and state programmatically. Native HTML elements come first; ARIA only when no native element fits.
- Compliant: Buttons are `<button>`, links are `<a href>`, inputs are native controls. A justified custom widget carries the correct ARIA role, an accessible name, and state attributes (`aria-expanded`, `aria-selected`, `aria-checked`) that the code actually updates.
- Violation: A `<div>`/`<span>` with a click handler acts as a button or link without `role`, accessible name, and keyboard support; a custom widget's visual state changes without the matching ARIA state update. A custom widget that exposes an equivalent name, role, state, and keyboard behavior conforms; suggest the native element as advisory, not a violation.

### Keyboard access: A11Y-3 (SC 2.1.1, 2.1.2, 2.4.3)
Three sub-checks; report each under its own ID. Source criteria for the group:

- Objective: All functionality is operable through a keyboard, with no traps and a sensible focus order.
- Compliant: Pointer handlers on non-native elements are paired with `tabindex="0"` and key handling (Enter/Space); `tabindex` values are only `0` or `-1`; overlays can be dismissed with Escape.
- Violation: A mouse/touch-only handler (`onclick`, `onmousedown`, hover-only reveal) on an element keyboard users cannot reach or activate; a widget that captures focus with no keyboard exit. A positive `tabindex` is a violation only when the resulting sequential focus order no longer preserves meaning and operability; when the order cannot be judged from the diff, report it as advisory for runtime verification.

### A11Y-3a: Keyboard operable (SC 2.1.1)
- **Check:** A pointer or hover handler on a non-native element must be paired with keyboard reachability (`tabindex="0"`) and activation handling (Enter/Space), and content revealed on hover must also be reachable by keyboard.
- **How to find:** For every changed `onClick`, `onMouseDown`, `onMouseUp`, `onTouchStart`, `onMouseEnter`/`:hover`-only reveal on an element that is not natively focusable, look for `tabIndex`/`tabindex="0"` and an `onKeyDown`/`onKeyUp`/`@keydown` handler for Enter and Space on the same element, or a `:focus`/`:focus-within` rule matching the hover rule.
- **Consequence:** keyboard and switch users cannot reach or activate the function → action required.
- **Fix:** use a `<button>`; otherwise add `tabindex="0"` and Enter/Space handling.

### A11Y-3b: No keyboard trap (SC 2.1.2)
- **Check:** A widget or overlay that captures focus must provide a keyboard exit, and overlays must be dismissible with Escape.
- **How to find:** In changed modal, drawer, popover, menu and editor code, look for focus-trap logic (`focus-trap`, `inert`, `keydown` handlers that redirect Tab) and confirm an Escape handler or a focusable close control exists. Open the shared overlay component if the changed code wraps one.
- **Consequence:** keyboard users are stuck and must reload the page → action required.
- **Fix:** add an Escape handler and a focusable close button.

### A11Y-3c: Focus order (SC 2.4.3)
- **Check:** `tabindex` values must be only `0` or `-1`, unless the resulting sequential focus order still preserves meaning and operability.
- **How to find:** Grep changed lines for `tabindex="[1-9]`/`tabIndex={[1-9]`. When the resulting order cannot be judged from the diff, report it as advisory for runtime verification.
- **Consequence:** focus jumps out of reading order → recommended when the order is visibly wrong, informational (advisory) when it cannot be judged.
- **Fix:** remove positive `tabindex` and order the DOM to match the visual order.

### A11Y-4: Focus visibility and management (SC 2.4.7, 2.4.11)
- **Check:** A focus outline must not be removed without a visible replacement, and a modal, drawer or menu must move focus into itself on open and restore focus to its trigger on close.
- **How to find:** Grep changed CSS/styles for `outline: none`, `outline: 0`, `outline-width: 0`, `box-shadow: none` on `:focus`. Look for a `:focus-visible` (or `:focus`) replacement in the same rule set; also search the repo's global stylesheets (including unchanged files) for a `:focus-visible` rule that covers the element, and cite it if it exists. For changed modal/drawer/menu components, look for an initial `focus()` call or `autoFocus`, a trap, and a restore to the trigger ref on close; open the shared overlay wrapper if one is used.
- **Consequence:** keyboard users lose track of where they are, or focus stays behind the dialog → action required.
- **Fix:** add a `:focus-visible` style with at least 3:1 contrast against the unfocused state; focus the dialog on open and the trigger on close.
- Objective: Keyboard focus is always visible and lands in the right place after UI transitions.
- Compliant: `outline: none` / `outline: 0` only appears together with a visible replacement (`:focus-visible` style at least 3:1 against the unfocused state); opening a modal/drawer moves focus into it and closing restores focus to the trigger.
- Violation: A focus outline is removed with no visible replacement in the same change; a modal/drawer/menu is added with no focus move, trap, or restore logic.

### Forms, labels, and errors: A11Y-5 (SC 3.3.1, 3.3.2, 1.3.5)
Three sub-checks; report each under its own ID. Source criteria for the group:

- Objective: Every form control has a programmatic label; errors are identified in text and associated with the field.
- Compliant: Inputs have `<label for>`, `aria-label`, or `aria-labelledby`; error messages are rendered as text and linked via `aria-describedby` with `aria-invalid` set; personal-data fields carry `autocomplete` tokens.
- Violation: A form control is added or changed with no programmatic label (placeholder alone is not a label); validation errors are shown only visually (color/border/toast) with no text associated to the field; a field collecting personal data (name, email, phone, address, payment) omits its `autocomplete` input-purpose token or uses an invalid one.

### A11Y-5a: Programmatic label (SC 3.3.2)
- **Check:** Every form control added or changed must have a programmatic label (`<label for>`, a wrapping `<label>`, `aria-label` or `aria-labelledby`); a placeholder alone is not a label.
- **How to find:** For each changed `<input>`, `<select>`, `<textarea>` and custom input component, match its `id` to a `<label for>`, or find a wrapping `<label>`, `aria-label` or `aria-labelledby`. Open the input component if it is shared and check whether it renders a label from a prop.
- **Consequence:** screen-reader users hear "edit text" with no purpose → action required.
- **Fix:** add a visible `<label for>`.

### A11Y-5b: Error identification (SC 3.3.1)
- **Check:** A validation error must be rendered as text and associated with its field (`aria-describedby`, with `aria-invalid` set), not shown only by color, border or a toast.
- **How to find:** In changed validation code, find where the error state is set and what it renders: a class or style change only (red border) is a finding; text with no `aria-describedby` link from the field is a finding.
- **Consequence:** users who cannot see the color do not know the field is invalid or why → action required.
- **Fix:** render the error text, give it an `id`, point `aria-describedby` at it, set `aria-invalid`.

### A11Y-5c: Input purpose (SC 1.3.5)
- **Check:** A field collecting personal data (name, email, phone, address, payment) must carry a valid `autocomplete` input-purpose token.
- **How to find:** For changed inputs whose name, id, type or label indicates personal data, look for `autocomplete` and check its value against the HTML input-purpose tokens (`name`, `given-name`, `email`, `tel`, `street-address`, `postal-code`, `cc-number`...).
- **Consequence:** autofill and assistive tools cannot fill or identify the field → recommended.
- **Fix:** add the matching token.

### A11Y-6: Media and motion (SC 1.4.2, 2.2.2, 1.2.2)
- **Check:** Media must not autoplay with sound without an immediate pause/stop/mute control, moving or auto-updating content over 5 seconds must have a pause mechanism, and prerecorded video with audio must offer captions.
- **How to find:** Grep changed lines for `autoplay`/`autoPlay`, `<video`, `<audio`, carousel/slider/ticker components, `setInterval` driving slides, and CSS `animation` with `infinite` or durations over 5s. Check for `muted`, `controls`, a pause button, and `<track kind="captions">` or a stated captioning pipeline. If the diff cannot establish whether the video has audio or qualifies for an exemption, report it as advisory.
- **Consequence:** sound interferes with screen readers; motion distracts or harms users; deaf users lose the audio content → action required (informational when advisory).
- **Fix:** add `muted` or `controls`, a pause control, and a captions track.
- Objective: Nothing plays or moves automatically without user control.
- Compliant: Audio/video does not autoplay with sound, or provides an immediate pause/stop/mute control; auto-updating or moving content (carousels, tickers, animations over 5s) has a pause mechanism; prerecorded video offers captions (`<track kind="captions">` or a stated captioning pipeline).
- Violation: `autoplay` media without controls or muting; a carousel or animation with no pause; a prerecorded video containing audio added with no captions track and no caption story. Silent or purely visual video, and media that is a clearly labeled alternative for equivalent page text, are exempt from the captions check. If the diff cannot establish whether the video has audio or qualifies for an exemption, report it as advisory for content verification, not a violation.

### A11Y-7: Page language and title (SC 3.1.1, 3.1.2, 2.4.2)
- **Check:** A changed page shell, layout or document template must declare a correct `<html lang>` and a descriptive `<title>`, and changed content that introduces a passage in another language must mark it with `lang` on its element.
- **How to find:** Document-level checks apply only when the diff touches `index.html`, `_document`, `layout`, `app.html` or similar shells: look for `lang=` on `<html>` and a non-empty, page-specific `<title>` (or the framework's head/title API). For any changed content, look for text in another language with no `lang` attribute on its element.
- **Consequence:** screen readers use the wrong pronunciation; users cannot tell pages apart → recommended.
- **Fix:** set `lang`; give each page a specific title.
- Objective: Documents declare their language and have descriptive titles; passages in a different language are marked. Document-level checks (`<html lang>`, `<title>`) apply only when the diff touches page shells, layouts, or document templates; the language-of-parts check applies to any changed content.
- Compliant: `<html lang="...">` present and correct; `<title>` describes the page; inline language changes use `lang` on the element.
- Violation: A page template is added or changed with a missing/wrong `lang` attribute or an empty/generic `<title>`; changed content introduces a passage in another language with no `lang` attribute on its element.

### A11Y-8: Contrast declared in code (SC 1.4.3, 1.4.11)
- **Check:** When both colors of a pair are literal values in the changed code, text contrast must be at least 4.5:1 (3:1 for large text) and UI component/graphic contrast at least 3:1.
- **How to find:** In changed styles, find rules or components where both foreground and background are literals (hex, `rgb()`, `hsl()`, named colors, or an explicit token pair whose values are in the diff). Compute the WCAG relative-luminance ratio by hand. If either side comes from inheritance, a theme variable, or an image, do not guess: report the pair as advisory.
- **Consequence:** low-vision users cannot read the text or see the control → action required for a computed failure, informational when advisory.
- **Fix:** darken or lighten one side until the ratio passes.
- Objective: Text contrast is at least 4.5:1 (3:1 for large text) and UI component/graphic contrast at least 3:1.
- Compliant: Color pairs whose foreground and background are both literal values in the changed code meet the ratios.
- Violation: Both colors of a pair are visible as literals in the diff (same rule, same component, or an explicit token pair) and the computed ratio fails. WCAG's own exemptions apply: disabled/inactive controls, logos and brand names, purely decorative or incidental text, and nonessential graphics carry no contrast requirement. If either side of the pair is not determinable from the diff (inheritance, theme variables, images), do NOT guess: report the pair as advisory for runtime verification instead.

### A11Y-9: Label in name (SC 2.5.3)
- **Check:** For a control with visible text, the accessible name (`aria-label`/`aria-labelledby`) must contain that visible text, ideally at the start.
- **How to find:** For each button, link or input whose `aria-label`/`aria-labelledby` or whose visible text changed in the diff, read both the accessible name and the visible text. If the visible text comes from a component or translation key, open it (including unchanged files) and compare. Anchor on whichever of the two changed (the `aria-label` or the visible text) and cite where the other is defined.
- **Consequence:** voice-control users say the visible word and nothing happens → action required.
- **Fix:** make the accessible name start with the visible text, or drop the redundant `aria-label`.
- Objective: For controls with a visible text label, the accessible name contains that visible text.
- Compliant: `aria-label`/`aria-labelledby` on a labeled control starts with or contains the visible label text.
- Violation: A control's accessible name omits or contradicts its visible label (e.g. button text "Send" with `aria-label="Submit form"`), breaking voice-control activation.

### A11Y-10: Status messages (SC 4.1.3)
- **Check:** Status text injected without moving focus (save confirmations, result counts, loading/progress, cart updates) must be rendered in a live region (`role="status"`, `role="alert"` or `aria-live`).
- **How to find:** Find changed state that conditionally renders a message or toast. Check the element (or the shared toast/notification component it uses, including unchanged files) for `role="status"`, `role="alert"` or `aria-live`, or a focus move to the message.
- **Consequence:** screen-reader users never learn the action succeeded or failed → recommended.
- **Fix:** render the message inside a persistent `role="status"` container.
- Objective: Status updates that do not take focus are exposed to assistive technology.
- Compliant: Dynamically injected status text (save confirmations, result counts, loading/progress, cart updates) is rendered in a live region (`role="status"`, `role="alert"`, or `aria-live`).
- Violation: Changed code adds a visual-only status message with no live-region or equivalent programmatic announcement and no focus move.

### A11Y-11: Semantic structure (SC 1.3.1)
- **Check:** Structure visible on screen must be expressed in markup: headings use `<h1>`-`<h6>` without skipping levels within the changed content, lists use list elements, and data tables have header cells.
- **How to find:** Look for changed `<div>`/`<span>` with heading-like classes (`title`, `heading`, `h2`, large `font-size`/`font-weight`), repeated sibling divs rendered from an array with bullet styling, `<table>` with no `<th>`, and heading levels that jump (h1 to h3) inside the diff's own structure.
- **Consequence:** screen-reader users cannot navigate by heading, list or table header → recommended.
- **Fix:** use the semantic element; add `<th scope>`.
- Objective: Structure and relationships visible on screen are expressed in markup.
- Compliant: Headings use `<h1>`-`<h6>` without skipping levels within the changed content; lists use `<ul>`/`<ol>`/`<dl>`; data tables have `<th>` with `scope` (or `headers`); grouped nav/content uses landmarks or list markup.
- Violation: Changed code adds heading-styled text as a plain `<div>`/`<span>`, a visual list built from bare divs, a data table without header cells, or a heading level that skips (h1 to h3) within the diff's own structure.

### A11Y-12: Color-only information (SC 1.4.1, 1.3.3)
- **Check:** Color, shape or position must not be the only carrier of state, information or instructions.
- **How to find:** Look for changed conditional classes or styles that only swap color (`text-red`, `color: green`, `isError ? 'red' : 'gray'`) with no text, icon, underline, pattern or ARIA state change in the same branch; links styled `text-decoration: none` with only color difference; chart series distinguished only by color; instruction strings naming a color, shape or position ("the green button on the right").
- **Consequence:** color-blind and screen-reader users miss the state or cannot follow the instruction → action required.
- **Fix:** add one non-color cue (text, icon, underline) or reference the control's label.
- Objective: Color, shape, or position is never the only carrier of information or instructions.
- Compliant: State changes pair color with text, an icon, underline, or pattern; instructions reference labels ("select Submit"), not only sensory traits.
- Violation: Changed code conveys a state purely by class/style color swap with no text or non-color indicator (links distinguished by color alone, chart series by color alone), or adds instruction text that relies solely on shape/color/position ("click the green button on the right").

### A11Y-13: Link and button purpose (SC 2.4.4, 2.4.6)
- **Check:** Link and button text, or its programmatically associated context, must describe the target or action.
- **How to find:** Grep changed link and button text for "click here", "here", "read more", "learn more", "more", "details", "link". For each, check for an `aria-label`/`aria-labelledby` or an enclosing list item, table cell or heading that disambiguates it in the surrounding changed markup.
- **Consequence:** screen-reader users browsing a links list hear several identical "read more" links → recommended.
- **Fix:** make the text specific, or add an `aria-label` that starts with the visible text.
- Objective: Link and button text describes its target or action, in context.
- Compliant: Link text, or its programmatically associated context (`aria-label`, surrounding list item/heading), identifies the purpose.
- Violation: Changed code adds "click here" / "read more" / "learn more" links or generic button labels with no programmatic context that disambiguates them.

### A11Y-14: Pointer alternatives and target size (SC 2.5.7, 2.5.8)
- **Check:** A drag interaction must have a single-pointer or keyboard alternative, and an interactive target whose literal size is in the changed code must be at least 24x24 CSS pixels or adequately spaced.
- **How to find:** Grep changed lines for `draggable`, `onDragStart`, `useDrag`, `Sortable`, `react-beautiful-dnd`, `dnd-kit`, pan/resize handlers, and look for buttons, menus or inputs that perform the same action. For changed interactive elements with literal `width`/`height`/`padding`/`min-*` values, compute the target size; sizes not determinable from the diff are advisory, never guessed. Inline text links are exempt.
- **Consequence:** users who cannot drag, or who have limited dexterity, cannot complete the action → action required for a drag-only action, recommended for a computed undersized target.
- **Fix:** add move-up/move-down buttons or a keyboard handler; raise the target to 24x24 px or add spacing.
- Objective: Dragging is never the only way to perform an action, and pointer targets are at least 24x24 CSS pixels or adequately spaced.
- Compliant: Drag-to-reorder/resize/pan ships with a single-pointer or keyboard alternative (buttons, menu, input); interactive elements whose literal dimensions appear in the changed code are >= 24x24 px, or spacing compensates; inline text links are exempt.
- Violation: Changed code adds a drag-only interaction with no alternative, or an interactive target whose literal CSS size in the diff is under 24x24 px without the spacing exception. As with A11Y-8, sizes not determinable from the diff are advisory, never guessed.

### A11Y-15: Predictable interactions (SC 3.2.1, 3.2.2)
- **Check:** Focusing or changing a control must not submit a form, navigate, or move focus unless the user activates it explicitly or is warned in advance.
- **How to find:** Read changed `onChange`, `onBlur`, `onFocus`, `@change`, `(change)` handlers and look for `submit()`, `router.push`, `navigate(`, `window.location`, `history.push` or `.focus()` on another element. Ordinary controlled-input state updates (`setState`) are not context changes.
- **Consequence:** keyboard and screen-reader users are moved away while still choosing → action required.
- **Fix:** move the action behind an explicit button, or state the behavior before the control.
- Objective: Focusing or filling a control never causes an unexpected context change.
- Compliant: Navigation and submission run from explicit activation (click/Enter on a button); a control that auto-triggers change warns the user in advance.
- Violation: Changed code submits a form or navigates from an `onChange`/`onBlur`/`onFocus` handler (select-triggered navigation, auto-submit on last field) with no explicit user activation or prior warning.

## Coverage summary

End every review with the rule x file grid: for each changed UI file, which of
the nineteen checks (A11Y-1 to A11Y-15, with A11Y-3 and A11Y-5 counted as their sub-checks 3a-3c and 5a-5c) were evaluated and which were skipped and why, then the
violation count. "19 checks evaluated" without naming the files it covered is
not a coverage summary.

## What NOT to flag

Apply this false-positive gate last, per check, and say so whenever you drop a
finding, with which clause let it go.

- `alt=""` or `aria-hidden="true"` on a genuinely decorative image is compliant, not a missing alt (A11Y-1).
- Native interactive elements (`<button>`, `<a href>`, `<input>`) already provide role and keyboard support; do not demand redundant ARIA on them (A11Y-2, A11Y-3a).
- A custom widget that exposes an equivalent name, role, state and keyboard behavior conforms; suggest the native element as advisory, not a violation (A11Y-2).
- A shared component (including an unchanged one) that already supplies the label, role, keyboard handling, focus logic or live region satisfies the check for its callers.
- A positive `tabindex` whose effect on order cannot be judged from the diff is advisory, not a violation (A11Y-3c).
- `outline: none` with a `:focus-visible` replacement in the same rule set or in a global stylesheet that covers the element (A11Y-4).
- Silent or purely visual video, and media that is a clearly labeled alternative for equivalent page text, are exempt from the captions check (A11Y-6).
- A11Y-7's document-level checks fire only on document shells/templates, never on fragments or components; its language-of-parts check is not suppressed there.
- A11Y-8 findings require both literal colors in the diff; anything less is advisory, clearly labeled. Same for A11Y-14 target sizes. Disabled/inactive controls, logos and brand names, purely decorative or incidental text, and nonessential graphics carry no contrast requirement.
- A11Y-12: an underline, icon, text change, or ARIA state accompanying the color swap satisfies the rule; do not demand a second indicator beyond one non-color cue.
- A11Y-13: generic link text is compliant when its accessible name or enclosing list item/heading disambiguates it; check the surrounding changed markup before flagging.
- Inline text links are exempt from the target-size check (A11Y-14).
- A11Y-15 fires on context CHANGES (navigation, submission, focus moves), not on ordinary controlled-input state updates (`onChange` setState is fine).
- Storybook stories, test files, and fixtures: report findings as advisory context, not violations, unless the file ships to users.
- Rendered-page properties (cascade contrast, runtime focus order, zoom/reflow, screen-reader output): out of scope; see "What a diff can and cannot prove".
- Generic bugs, naming and style remarks with no check here; the general reviewer covers them.
- Anything that needs rendering, a scanner or assistive technology to confirm.

## Using this skill as a template

Copy this directory to `skills/<your-skill-name>/` in your own repository.
Keep the structure: a one-line review-lens `description`, one check per rule
with a stable ID, the WCAG SC it mirrors, a quotable **Check** line, **How to
find** steps and a **Consequence**, the criteria bullets, and the review
contract (full enumeration, rule x file coverage summary, per-rule
false-positive gate in "What NOT to flag"). If your organization targets a
different conformance level (A, AAA, EN 301 549), swap the rule set and keep
the contract. Treat the checks as a starting point and tune them against your
own pull requests and component library.
