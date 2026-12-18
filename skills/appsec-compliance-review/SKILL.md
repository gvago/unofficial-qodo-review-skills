---
name: appsec-compliance-review
description: "Use when a PR diff adds or modifies application code (endpoints, handlers, data access, outbound HTTP calls, routing) or committed configuration that can carry credentials, in a repository governed by an organization's written security policy. Answers: does the changed code break one of the organization's AppSec rules? Flags sensitive PUT/POST/DELETE endpoints with no authentication or server-side authorization (compared with the auth convention the repo's existing endpoints use), untrusted input concatenated into SQL, shell, templates or markup, user-influenced request destinations with no allow-list, debug/test/mock routes or auth bypasses reachable in production (including registration in an unchanged app setup file), and hardcoded secrets or connection strings; reports a per-rule, per-file coverage summary. Skip for docs-only diffs."
license: Apache-2.0
metadata:
  author: PR Agent Pro Team
  variant: review
  version: 2.0.0
---

# AppSec compliance review

A review lens for one question about the changed code: **does it break one of
the organization's written AppSec rules?** It supplies review criteria; it does
not run a scanner, the application or its tests.

Steering mode suits this skill: its false-positive gate differs per rule and SEC-1, SEC-3 and SEC-4 need the repository's auth convention, data flow and app setup; use rules mode only if you accept losing the gate and the coverage summary.

These five rules are a starting point. Replace them with your own
organization's rules; the review contract below is the part worth keeping.

## Consider Qodo's own security review first

Qodo has a dedicated security review capability, currently a research preview,
that covers general vulnerability detection. For most teams that is the better
option and worth asking about before maintaining a security rule list by hand.
Ask your Qodo contact whether it is available for your account.

Use a skill like this one when the rules are **yours** and generic scanning
cannot know them: an internal authorization convention, a house policy on
debug endpoints, a compliance clause you must show a specific per-rule verdict
for. That is also why this skill's coverage summary is per rule, an auditor
asks "was rule SEC-3 checked", which a vulnerability scanner does not answer.

## Pairing with a rule file

When the same rules also live in a machine-readable policy file in the repo
(for example `pr_compliance_checklist.yaml` at the root), that file is the
authoritative wording and the sections below must mirror it verbatim. If the
two ever differ, the policy file wins and this skill must be updated in the
same change.

Note that a rules platform may import BOTH files as separate rule sets, which
double-reports each finding. Ship one or the other unless you have a reason to
carry both.

## How to apply

1. Run every check below (SEC-1 to SEC-5) against every changed file. Do not
   sample. Quote the check's **Check** line as the guidance behind each
   finding and give its ID.
2. Read beyond the hunk when a check says so: the repository's existing
   endpoints and auth middleware (SEC-1), where a concatenated or outbound
   value comes from (SEC-2, SEC-3), and where a route or handler is registered
   (SEC-4), including unchanged files. If the repository has a policy file
   (see above), read it first; its wording wins.
3. Report only on changed lines. When the evidence lives in an unchanged file
   (the auth decorator every other endpoint uses, the app factory that
   registers a debug blueprint unconditionally, a helper that builds the
   query), anchor the finding on the changed line that depends on it and cite
   the unchanged file and line as evidence.
4. For each violation give: the rule ID, the file and line, the quoted
   **Check** line, the evidence in the code, and a concrete fix. Use the
   severity in the check's **Consequence** line.
5. You cannot run the application, a scanner or its tests. Do not ask for it
   and do not make a finding depend on it.
6. If a rule cannot be evaluated for a changed file (for example, the file is
   binary or generated), report that explicitly with the reason. An
   unevaluated rule is itself a finding, never a silent skip.
7. End with a coverage summary (format below).

## Checks

### SEC-1: Authentication & Authorization
- **Check:** A sensitive endpoint (PUT, POST or DELETE on loan management, payment and financial, document management, user and access control, or critical administrative functionality) must verify the caller's identity and check server-side authorization before performing the action or returning data.
- **How to find:** List every changed route or handler definition (`@app.post`, `@router.put`, `@PostMapping`, `app.delete(`, `[HttpPost]`, controller actions, GraphQL mutations). For each sensitive one, look in the handler and its decorators for authentication and an authorization check on the specific resource. Open two or three existing endpoints in the repo (unchanged files) to learn the convention (`require_auth`, `@login_required`, `@PreAuthorize`, an auth guard, router-level middleware), and open the router or app setup to see whether middleware already covers the new route. Anchor on the changed handler line; cite the convention's file and line.
- **Consequence:** any caller can move money, read documents or change access → action required.
- **Fix:** apply the repository's auth decorator or guard and an ownership/role check on the target resource.
- Objective: Every sensitive action and every access to data must enforce authentication and server-side authorization. Sensitive actions include PUT, POST and DELETE endpoints of loan management, payment and financial, document management, user and access control, and critical administrative functionality.
- Compliant: All sensitive endpoints verify the caller's identity and check server-side authorization before performing the action or returning data.
- Violation: A sensitive endpoint (PUT/POST/DELETE on loans, payments, documents, user management, or admin functionality) performs its action or returns data without authentication or without a server-side authorization check.

### SEC-2: Injection Prevention
- **Check:** Untrusted input must not be concatenated or interpolated into SQL, OS commands, templates, LDAP, XPath, HTML or JavaScript; use parameterized queries and safe encoders.
- **How to find:** Grep changed lines for query and execution sinks (`execute(`, `query(`, `raw(`, `cursor.`, `subprocess`, `os.system`, `exec(`, `eval(`, `render_template_string`, `innerHTML`, `dangerouslySetInnerHTML`, `v-html`, LDAP/XPath search calls) whose argument is built with `+`, f-strings, `%`, `.format`, template literals or `String.format`. Trace each interpolated variable back to its source (request parameters, headers, body, external data), opening helpers in unchanged files if the string is built there. Also work forward: for each changed handler that reads request input, follow that value into the helpers it is passed to (including unchanged files) and check whether it reaches one of these sinks unparameterized; anchor on the changed line that passes the input.
- **Consequence:** an attacker reads or alters data, or runs commands on the server or in users' browsers → action required.
- **Fix:** bind parameters; pass argument lists to process calls without a shell; use the template engine's auto-escaping or a safe encoder.
- Objective: Never concatenate untrusted input into SQL, OS commands, templates, LDAP, XPath, HTML, or JavaScript. Use parameterized queries and safe encoders.
- Compliant: Database access uses parameterized queries / prepared statements; shell commands, templates and markup are built with safe encoders, never by string concatenation of untrusted input.
- Violation: Untrusted input (request parameters, headers, external data) is concatenated or interpolated into a SQL query, OS command, template, LDAP/XPath expression, HTML or JavaScript.

### SEC-3: SSRF Prevention
- **Check:** Untrusted input must not directly or indirectly control the URL, host, IP, port or destination of a server-side request unless it is validated against an explicit allow-list with redirect and internal-range protections.
- **How to find:** Grep changed lines for outbound calls (`requests.`, `urllib`, `httpx`, `fetch(`, `axios`, `HttpClient`, `http.Get`, `RestTemplate`, `WebClient`, `curl_exec`, socket connects, webhook/callback senders). For each, trace the URL or host argument back to its source: request input, a value from an external API, or a database field users can set. Look for allow-list validation on that path (including helpers in unchanged files) and for redirect following, private/internal IP ranges, localhost and cloud metadata endpoints (`169.254.169.254`).
- **Consequence:** an attacker makes the server reach internal services or cloud metadata and leak credentials → action required.
- **Fix:** validate the destination against an explicit allow-list after DNS resolution, block internal ranges, and disable or re-validate redirects.
- Objective: Never allow untrusted input to directly or indirectly control server-side URLs, hosts, IPs, ports, or request destinations. Prefer explicit allow-lists and detect bypass risks involving redirects, DNS rebinding, private/internal IP ranges, localhost, and cloud metadata endpoints.
- Compliant: Server-side HTTP/network calls use fixed or strictly allow-listed destinations; any user-influenced destination is validated against an explicit allow-list with redirect and internal-range protections.
- Violation: A flow from user input, external APIs, or databases reaches an HTTP client or network call and controls the destination (URL, host, IP, port) without strict destination validation.

### SEC-4: Test Code & Debug Endpoint Exposure
- **Check:** Production code must not contain reachable test, debug, mock, demo, diagnostic or development-only functionality: test endpoints, debug routes, auth bypass mechanisms, hardcoded test users or data, mock services, or hidden administrative functionality.
- **How to find:** Grep changed lines for routes and names containing `debug`, `test`, `mock`, `demo`, `dev`, `internal`, `diag`, `backdoor`, `bypass`, `impersonate`; for environment checks (`if DEBUG`, `NODE_ENV !== 'production'`, `ENV == "dev"`) that enable extra behavior; for headers or query flags that skip auth; and for hardcoded test users or seeded credentials. Open the app factory, router or module registration (including unchanged files) to see whether the code is registered unconditionally in production builds. Anchor on the changed route or flag line; cite the registration.
- **Consequence:** attackers reach data dumps, skip authentication or use known test accounts in production → action required.
- **Fix:** remove the code, or register it only in non-production builds behind a build-time switch.
- Objective: Production code must exclude or securely disable all test, debug, mock, demo, diagnostic, or development-only functionality.
- Compliant: No test endpoints, debug routes, bypass mechanisms, hardcoded test users or data, mock services, or hidden administrative functionality reachable in production builds.
- Violation: Test/debug/mock/demo code, debug routes, auth bypass mechanisms, hardcoded test users, or environment checks exposing non-production functionality are present and reachable in production code paths.

### SEC-5: Secrets & Sensitive Data Protection
- **Check:** Secrets, tokens, passwords, private keys and connection strings must not be hardcoded in source code or in configuration committed to the repository.
- **How to find:** Grep changed lines, including config files, fixtures and eval files, for assignments to names containing `key`, `secret`, `token`, `password`, `passwd`, `pwd`, `credential`, `conn`, `dsn`; for `-----BEGIN` key blocks; for URLs with `user:pass@`; and for provider token shapes (`AKIA`, `ghp_`, `xox`, `sk_live_`, `AIza`). A value read from an environment variable or a secret manager is not a finding.
- **Consequence:** anyone with repository access, or any leak of it, gets the credential → action required.
- **Fix:** load the value from the secret manager or environment configuration, and rotate the exposed secret.
- Objective: Never hardcode secrets, tokens, passwords, private keys, or connection strings in source code.
- Compliant: Secrets are loaded from a secret manager or environment configuration; no credential material appears in the codebase.
- Violation: A secret, token, password, private key, or connection string is hardcoded in source code or configuration committed to the repository.

## Coverage summary

End with a coverage summary reporting the rule x file grid, not just rule
totals: for each changed file, which of the five rules were evaluated and
which were skipped and why, then the violation count. "5 rules evaluated"
without naming the files it covered is not a coverage summary.

## What NOT to flag

Apply this false-positive gate last, per rule; it is not universal. Say so
whenever you drop a finding, with which clause let it go.

- SEC-2 and SEC-3 turn on untrusted input. Drop a finding when the input is not attacker controlled or the code is unreachable from production.
- SEC-1, SEC-4 and SEC-5 do not require attacker-controlled input at all. A missing authorization check, a debug route, or a hardcoded credential is a violation on its own. Drop one only when the code is genuinely unreachable from any production build, never because the input looks trusted.
- "Unreachable from production" means proven unreachable, not inferred from a path or filename. You usually cannot prove it from the changed lines alone; open the registration or build configuration. When you still cannot prove it, evaluate the file on its contents and report the finding.
- Test fixtures and eval files are source code. A credential committed in one is still an SEC-5 violation; report it and note the context. Obvious placeholder values are still findings: policy is about the pattern, and the reviewer cannot tell a fake secret from a real one.
- SEC-1: endpoints covered by router-level or global auth middleware (cite it), read-only GET endpoints on non-sensitive data, and endpoints outside the sensitive categories.
- SEC-2: parameterized queries, ORM query builders with bound values, and process calls with an argument list and no shell.
- SEC-3: outbound calls to fixed, configuration-defined destinations.
- SEC-5: values read from environment variables or a secret manager; names of variables that hold secrets without a literal value.
- General vulnerabilities with no rule here; the general reviewer and Qodo's security review cover them.
- Anything that needs running the application, a scanner or its tests to confirm.

## Using this skill as a template

Copy this directory to `skills/<your-skill-name>/` in your own repository and
replace the rule sections with your organization's rules. Keep the structure:

- Frontmatter `description` must read as a review lens (when to fire, the
  review question, what it flags, when to skip), on one line. The relevance
  filter reads only this.
- One check per rule with a stable ID, a quotable **Check** line, **How to
  find** steps, a **Consequence** with severity, and the full
  objective/compliant/violation criteria copied verbatim from your source
  document. Do not paraphrase or condense the criteria: a shortened rule
  narrows what the review checks. Name the source document and state that it
  wins on any difference.
- The review contract (full enumeration, rule x file coverage summary,
  per-rule false-positive gate in "What NOT to flag") is what turns a rules
  document into a review a security team can trust; keep it verbatim. If you
  add rules, classify each one in the gate as input-dependent or not: a gate
  that assumes every rule needs attacker-controlled input silently drops the
  ones that don't.
- Treat the checks as a starting point and tune them against your own pull
  requests.
