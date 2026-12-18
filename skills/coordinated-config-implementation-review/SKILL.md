---
name: coordinated-config-implementation-review
description: "Use when a PR diff changes configuration or client code (routes, endpoints, config keys, feature bindings, client calls) that depends on an endpoint, configuration consumer or interface implemented in another repository. Answers: is the cross-repository implementation this change relies on actually present, and what must merge or deploy first? Flags a required endpoint, binding or consumer that is absent or incomplete in the companion code, and real rollout dependencies on companion code that is implemented but not yet merged or deployed. Uses linked or same-ticket companion PRs (including open ones) and their inspected source as evidence before claiming an implementation is missing, and reports inaccessible companions as uncertainty. Skip changes with no cross-repository dependency."
license: Apache-2.0
metadata:
  author: gvago
  variant: review
  version: 2.0.0
---

# Coordinated config and implementation review

A review lens for one question: **is the cross-repository implementation this
change relies on actually present, and what must merge or deploy first?**
Before reporting that a config change has no matching implementation in another
repository, check for companion PRs linked directly or through the same ticket
ID. It supplies review criteria; it uses source and accessible review tools and
never claims to have executed a service, deployment or integration test.

## How to apply

1. Run every check below (CC1–CC6). Quote the check's **Check** line as the
   guidance behind each finding and give its ID.
2. Read beyond the diff: read the ticket, follow its repository/PR references
   when accessible, and inspect companion PR changes, including open PRs.
3. Report only on changed lines. Anchor each finding on the changed config or
   client line that depends on the companion code; cite the companion PR,
   inspected commit, path and relevant code as evidence.
4. Every finding states its concrete consequence and uses the severity in the
   check's **Consequence** line.
5. You cannot run the service, a deployment or an integration test. Do not ask
   for it and do not make a finding depend on it.

## Checks

### CC1. Look for companion PRs before judging missing implementation
- **Check:** A finding must not claim that a cross-repository implementation is missing until companion PRs linked directly or through the same ticket ID have been searched for and inspected.
- **How to find:** Read the ticket and follow its repository/PR references when accessible. Search available PR metadata for the ticket ID, including open PRs; do not limit investigation to the default branch.
- **Consequence:** a missing-implementation claim made without this search is unsupported and must not be reported; the search feeds CC3–CC6.

### CC2. Verify the actual endpoint, binding and consumer
- **Check:** Companion code must be judged by the actual endpoint, binding and effective consumer it contains, not by a ticket reference, filename, PR title or claimed implementation.
- **How to find:** In each companion PR, open the handler, route registration, config binding and the code that consumes the changed key or calls the changed endpoint. Match names, paths, methods and shapes against the changed config line. Cite the companion PR, inspected commit, path and relevant code.
- **Consequence:** without this the review either misses a mismatch or invents one; it decides whether CC4 applies.

### CC3. Distinguish merged, awaiting merge and not implemented
- **Check:** Each finding must state whether the companion code is merged, open (awaiting merge) or not implemented, as recorded at review time.
- **How to find:** Record the companion PR's state and the inspected commit. Do not treat open code as deployed, or a later merge as historical availability.
- **Consequence:** a reader cannot tell whether the change is safe to merge now; implemented-but-unmerged code is an integration dependency (CC5), not a missing implementation (CC4).

### CC4. Keep the missing-contract warning
- **Check:** A concrete warning must be kept when a required endpoint, binding or consumer is absent or incomplete in all inspected companion code, even when a companion PR exists.
- **How to find:** List every contract the changed config or client line requires (each route, key, binding). For each, find the implementing code from CC2. Any contract with no implementing code is a finding; name it. Distinguish this defect from an implemented-but-unmerged integration dependency.
- **Consequence:** the config references a contract nothing serves, so it fails when it is used → action required.

### CC5. State the conditions for safe rollout
- **Check:** When the change depends on companion code that is not yet merged or deployed, the finding must state the conditions for safe rollout (required merge or deployment order) without inventing a strict order.
- **How to find:** From CC3, list companion code that is open or merged but not known to be deployed. Check whether defaults or compatibility make either order safe. Do not invent a strict deployment order when compatibility/defaults are unverified, and do not equate merge with deployment.
- **Consequence:** shipping in the wrong order breaks the integration until the companion lands → recommended.

### CC6. Report inaccessible companions as uncertainty
- **Check:** When companion PRs or source are inaccessible, the finding must describe the uncertainty and must not assume the implementation is missing or deployed.
- **How to find:** Note every companion reference you could not read (access denied, repository not available). Say what could not be verified and what the reviewer should confirm.
- **Consequence:** the dependency is unverified and must be confirmed by a person before merge → informational.

## What NOT to flag

- Changes with no cross-repository dependency.
- A missing implementation when an inspected companion PR implements the contract; report the rollout dependency (CC5) instead.
- A missing implementation inferred only from the default branch, a ticket reference, filename or PR title.
- A strict deployment order when compatibility or defaults make either order safe, or are unverified.
- Generic bugs with no check in this skill, style-only remarks, and anything that needs execution to confirm.

This lens is a starting point: tune the checks to how your repositories link tickets and companion PRs.
