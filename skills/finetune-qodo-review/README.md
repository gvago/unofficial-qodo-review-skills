# Fine-tune Qodo review: beta

A workflow skill for the customer's coding assistant, not a review lens to import into Qodo. It diagnoses review noise and misses, investigates available code, PR history and dismissal reasons, and proposes a repository-specific correction without trading away real defect detection. It does not train model weights.

## Use

Copy this directory into your coding assistant's supported skill directory. Invoke `finetune-qodo-review` with a problematic PR or finding, what is wrong or missing, and available evidence. Start with read access. Do not provide secrets in chat.

Example request:

> Use finetune-qodo-review on this PR. Qodo is treating developer-local settings as deployed contract evidence. Investigate the actual provider and deployment context, propose a corrective repo skill, and help configure and validate it after I approve the exact changes.

The agent should inspect evidence, ask only material questions, provide exact corrective artifacts, propose their Qodo mode and scope, obtain authority for writes, verify setup, and compare completed reviews against the original problem plus real-defect controls. Missing access or approval must be reported, not bypassed. It should not stop at a skill file when authorized execution is available.

## Three distinct mechanisms

- Canonical policy/architecture files retain authoritative requirements.
- A steering skill teaches conditional investigation and review reasoning over those sources.
- Rules/enforcement mode checks extracted objective requirements; it does not execute the full investigative procedure.
- Optional REVIEW.md provides repository context and pointers to the skill and canonical files. It must not duplicate rules, standards or checklists.

Install this workflow in the coding assistant. Only the generated corrective review skill is considered for import into Qodo. Verify support, imported state, mode and complete scope before relying on it.

## Evaluation and limits

Observed tests before the beta packaging rename:

1. A sequential four-turn infrastructure interview rejected blanket public-ingress suppression, preserved SSH/IAM defect controls, proposed a steering skill and initially omitted REVIEW.md. After a navigation problem was supplied, it generated a pointer-only REVIEW.md.
2. A saved synthetic payment PR diff and consumer/provider snapshots, plus the complaint, produced a corrective `deployed-contract-evidence` steering skill without access to the earlier remedy. It distinguished developer-local/mock evidence from runtime/deployment evidence while retaining actual contract breaks. Compatible source behavior and an in-memory required-field break were exercised.

These are bounded model-behavior and artifact-generation observations, not production reliability measurements. The saved-PR evaluation did not retrieve a live PR review/history because GitHub API access was unavailable in that context. Customer facts and file paths in the interview were synthetic. Host tools were present; this was not a proven sterile harness. The beta packaging changes the skill's name, trigger description and status banner; no semantic workflow changes were added after those tests.

Not yet exercised end to end by this version: publication of its generated remedy, Qodo import/configuration, and a completed Qodo baseline/treatment review. Historical remedy tests do not substitute for that chain. No general precision/recall increase is claimed. Higher acceptance and fewer comments alone do not establish better quality.
