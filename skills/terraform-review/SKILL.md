---
name: terraform-review
description: "Use when a PR diff adds, renames, removes or modifies Terraform/OpenTofu resources, modules, variables, outputs, backends, moved/import/removed blocks or Terraform CI scripts (.tf, .tofu, .tfvars, .tftest.hcl, pipeline files running terraform). Answers: will this change destroy and recreate infrastructure, put secrets into state or outputs, fail to plan on the declared Terraform version, or make state unsafe? Flags renamed addresses with no moved block, count indexes used as identity, credentials in outputs or state, features newer than the required_version floor (read from versions files even when unchanged), unsafe destroy/state operations, and hardcoded IDs for resources the repo already manages. Skip for diffs with no Terraform or Terraform pipeline changes, and for formatting-only changes."
license: Apache-2.0
metadata:
  author: Anton Babenko
  adapted_by: PR Agent Pro Team; restructured for steering by gvago
  source: https://github.com/antonbabenko/terraform-skill (terraform-skill v1.17.1)
  variant: review
  version: 2.0.1
---

# Terraform review

A review lens for one question about changed Terraform/OpenTofu code: **will
this change destroy and recreate infrastructure, leak a secret, fail to plan on
the declared Terraform version, or make state unsafe?** It supplies review
criteria; it does not run `terraform`.

These are Terraform-specific failure modes that look like ordinary, valid HCL.
Report them even when the configuration is syntactically correct and would
apply cleanly on a fresh account.

## How to apply

1. Run every check below (TF1–TF17) against the changed code. Quote the
   check's **Check** line as the guidance behind each finding and give its ID.
2. Read beyond the hunk. Before judging, open:
   - every `terraform {}` block (usually `versions.tf`, `main.tf`, `backend.tf`)
     to learn the `required_version` floor and provider versions, even when
     those files are unchanged;
   - existing `moved`, `import` and `removed` blocks (search all `.tf` files);
   - the resources and data sources the changed code references by name.
3. Report only on changed lines. When the evidence lives in an unchanged file
   (the version floor, an existing resource, a backend), anchor the finding on
   the changed line that depends on it and cite the unchanged file and line.
4. You cannot run `init`, `validate`, `plan` or `apply`. Do not ask for it and
   do not make a finding depend on it.

## Checks

### Identity: destroy and recreate

### TF1. Address renamed without a `moved` block
- **Check:** A change that renames or re-parents a resource or module address must add a `moved` block from the old address to the new one.
- **How to find:** For each resource or module block the diff removes, look for an added block of the same type with the same or near-same arguments (a rename), or the same resource now inside a module. Then search every `.tf` file for `moved {` with that `from`. Also treat a `count` ↔ `for_each` conversion of an existing resource as a rename of every instance. Anchor on the added block.
- **Consequence:** plan shows destroy + create of the live resource; data in buckets, databases or disks is lost → action required.
- **Fix:** `moved { from = <old address> to = <new address> }` in the same PR.

### TF2. `count` index used as identity
- **Check:** A collection of long-lived resources must be keyed with `for_each` on stable keys, not created with `count` over a list and addressed by `count.index`.
- **How to find:** Grep the changed lines for `count = length(` and for `[count.index]` indexing into a variable or local list. `count = var.enabled ? 1 : 0` and fixed small counts of identical replicas are fine.
- **Consequence:** removing or reordering one list element shifts every later index and destroys/recreates those resources → recommended; action required when the resources hold data (buckets, databases, volumes).
- **Fix:** `for_each = toset(var.names)` (or a map keyed by a stable field) and `each.key`.

### TF3. `for_each` keys unknown at plan time
- **Check:** `for_each` keys must be known at plan time, not derived from attributes computed at apply (IDs, ARNs, generated names).
- **How to find:** For each changed `for_each`, trace the key expression; flag keys built from `<resource>.<attr>` of resources created in the same configuration. Values used only in `each.value` are fine.
- **Consequence:** plan fails with "Invalid for_each argument" on a fresh environment → action required.
- **Fix:** key by input variables or static names and look up the computed value inside.

### TF4. `moved` / `removed` misuse
- **Check:** A `moved` block must not cross a provider boundary or sit inside a module the same change removes, and resources leaving management must use `removed` (1.7+) rather than disappearing silently.
- **How to find:** For each changed `moved` block, check that `from` and `to` are the same resource type and that the module containing it is not deleted in this diff. For each deleted resource block with no replacement, check for a `removed` block or an explanation that destruction is intended.
- **Consequence:** the move is ignored and the resource is destroyed → action required.
- **Fix:** do the move before removing the module; use `import` + `removed` across providers.

### Secrets: state, plan and outputs

### TF5. Credential exposed in an output or plan
- **Check:** Outputs must not contain passwords, keys, tokens or connection strings that embed them, even when marked `sensitive = true`, and `nonsensitive()` must not be applied to a secret.
- **How to find:** For each changed `output`, expand the value expression: a reference to a variable, resource attribute or local whose name or source is a secret (`password`, `secret`, `token`, `key`, `*_string` of a secret version, interpolated URLs containing them) is a finding. Grep the diff for `nonsensitive(`.
- **Consequence:** the secret is written to state outputs, readable by anyone with `terraform output` or remote-state access → action required.
- **Fix:** output only non-secret identifiers (endpoint, port, secret ARN); consumers read the secret from the secret manager.

### TF6. Secret stored in state
- **Check:** A secret must not be passed to a resource argument that stores it in state: on a `required_version` floor of 1.11 or later use the argument's write-only variant (`password_wo`, `secret_string_wo`, other `*_wo`); on any floor prefer a provider-managed secret; and a `*_wo` argument must not be fed by a data source that reads the same secret into state (use an `ephemeral` resource, 1.10+).
- **How to find:** Read the floor (How to apply, step 2). For each changed `password =`, `master_password =`, `secret_string =` and similar argument fed from a variable or data source, flag it on every floor; on 1.11+ name the `*_wo` variant, below 1.11 name the provider-managed option (for example `manage_master_user_password = true`) or a secret-manager reference. For each changed `*_wo` argument, trace its value: a `data` source that returns the secret value (`aws_secretsmanager_secret_version`, `vault_generic_secret`) is a finding.
- **Consequence:** the secret sits in plaintext in the state file → recommended; action required when the state backend is shared or unencrypted.
- **Fix:** `password_wo` + `password_wo_version`, a provider-managed secret, or an `ephemeral` secret read.

### TF7. Plaintext secret in code, defaults or tfvars
- **Check:** Secret values must not appear as literals in `.tf` files, variable defaults or committed `.tfvars`, and must not be passed through provisioner or `local-exec` commands.
- **How to find:** Grep changed lines for `default =` on secret-named variables, literal values for `password`/`token`/`key` arguments, committed `*.tfvars` with such keys, and secrets interpolated into `command =`.
- **Consequence:** the secret is in Git history and CI logs → action required.
- **Fix:** remove it, rotate it, and inject it from a secret manager or CI secret.

### State and destroy safety

### TF8. State or backend made unsafe
- **Check:** State files must not be committed, shared configurations must use a remote backend with locking, and environments must not share a backend key.
- **How to find:** Look for added `*.tfstate*` files, missing `.gitignore` entries, a removed or `local` backend, and backend `key`s duplicated across environment folders (compare each environment's backend config).
- **Consequence:** state with secrets in Git, concurrent applies corrupting state, or a dev apply changing prod → action required.
- **Fix:** remote backend with locking and encryption; one key per environment.

### TF9. Destroy or state operation without review
- **Check:** Scripts and pipelines must not run `destroy -auto-approve`, targeted destroys, `force-unlock`, manual state edits or `state rm/mv` without a reviewed plan step; production apply must use the saved plan.
- **How to find:** Grep changed shell, Makefile and CI files for `terraform destroy`, `-auto-approve`, `-target`, `force-unlock`, `state rm`, `state mv`, and an apply job that runs `plan` again instead of applying the plan artifact.
- **Consequence:** unreviewed deletion of live infrastructure → action required.
- **Fix:** `plan -destroy -out` reviewed and approved before apply; declarative `moved`/`removed`/`import` blocks instead of state commands.

### Version floors

### TF10. Feature newer than the `required_version` floor
- **Check:** A feature must not be used when the configuration's `required_version` allows a Terraform version older than the feature's minimum (table below).
- **How to find:** Read every `required_version` constraint, including in unchanged files, and take the lowest Terraform version that satisfies all of them together (the root module's constraint and those of every module it calls). For each changed line using a feature from the table, compare. Anchor on the changed line that uses the feature and cite the file and line of the `required_version` constraint. If no constraint exists, flag features from 1.10 onward as recommended.
- **Consequence:** `init`/`plan` fails, or the argument is ignored, for anyone on an allowed older version → action required when the floor is demonstrably too low.
- **Fix:** raise `required_version` in the same PR, or use the older equivalent.

| Feature | Minimum |
|---|---|
| `moved` blocks, `nullable = false` | 1.1 |
| `optional()` attributes with defaults | 1.3 |
| `import` blocks, `check` blocks | 1.5 |
| `terraform test` (`.tftest.hcl`) | 1.6 |
| `removed` blocks, `mock_provider` | 1.7 |
| provider-defined functions (`provider::x::f`) | 1.8 |
| variable validation referencing other variables | 1.9 |
| S3 backend `use_lockfile`, `ephemeral` resources/values | 1.10 |
| write-only arguments (`*_wo`) | 1.11 |

### TF11. Guardrail that does not guard
- **Check:** A `check` block must not be relied on to stop an apply; blocking conditions must use `precondition`/`postcondition` or variable `validation`.
- **How to find:** For each added `check` block, read the PR's intent from names and messages; if it guards something that must not be deployed (open access, missing encryption, wrong environment), flag it.
- **Consequence:** the condition only warns; the bad apply proceeds → recommended.
- **Fix:** move the condition into a `lifecycle { precondition { ... } }` or `validation` block.

### Configuration hygiene

### TF12. Hardcoded ID for something the repo manages or can look up
- **Check:** Changed code must not hardcode cloud IDs or ARNs (`vpc-`, `subnet-`, `sg-`, `ami-`, `arn:aws:...`, account IDs) for resources the configuration manages or can read with a data source.
- **How to find:** For each literal ID in changed lines, search the repo for a resource or data source of the matching type (`aws_security_group`, `aws_vpc`, `aws_subnet`, ...). If one exists, name it and its address.
- **Consequence:** the reference breaks in every other account, region or environment and silently diverges from the managed resource → recommended.
- **Fix:** reference the resource attribute (`aws_security_group.db.id`) or a data source.

### TF13. Drift hidden with `ignore_changes`
- **Check:** `ignore_changes = all` or a broad ignore list must not be added to silence plan noise.
- **How to find:** Grep changed `lifecycle` blocks. A narrow ignore of an attribute another system owns (autoscaling `desired_count`, tags set by a controller) with that reason visible is fine.
- **Consequence:** real configuration changes stop applying → recommended.
- **Fix:** fix the drift source or ignore only the owned attribute.

### TF14. Network and encryption defaults on new resources
- **Check:** New security rules must not open non-HTTP(S) ingress to `0.0.0.0/0` or `::/0`, and new data stores must enable encryption at rest.
- **How to find:** Check changed `ingress`/`aws_vpc_security_group_ingress_rule` CIDRs and ports, and `storage_encrypted`, `kms_key_id`, bucket encryption settings on new data stores. On AWS provider v5+, flag new inline `ingress`/`egress` blocks in `aws_security_group` as informational.
- **Consequence:** database or admin ports reachable from the internet; unencrypted data → action required for ingress on data/admin ports, otherwise recommended.
- **Fix:** restrict CIDRs to known ranges or security groups; enable encryption.

### TF15. Iteration that is order-dependent or shadowed
- **Check:** `dynamic` blocks must not iterate `toset()` of objects, and must not use `each.value` where the inner iterator was intended.
- **How to find:** Read changed `dynamic` blocks: the `for_each` source type, and which iterator name the `content` uses.
- **Consequence:** noisy plans or wrong values in nested blocks → recommended.
- **Fix:** iterate a list or a map with stable keys; set `iterator =` and use it.

### TF16. Weak module contracts
- **Check:** New module inputs must declare `type` and `description`; long-lived object inputs must use typed `object({...})` with `optional()` rather than `map(any)` or `any`.
- **How to find:** Read changed `variable` and `output` blocks.
- **Consequence:** callers pass wrong shapes that fail late → informational.
- **Fix:** add `type`, `description`, and typed optional attributes.

### TF17. State plumbing the stack does not need
- **Check:** `terraform_remote_state` must not read values from a stack the same repository manages when a module output can pass them, and on a floor of 1.10 or later an S3 backend should use `use_lockfile` rather than add a DynamoDB lock table.
- **How to find:** For each added `terraform_remote_state` data source, check whether its backend key belongs to a root module in this repository. For each changed S3 backend that adds `dynamodb_table`, read the floor.
- **Consequence:** hidden coupling between stacks, or an extra table to run and secure → informational.
- **Fix:** pass values through module outputs; use `use_lockfile = true` on 1.10+.

## What NOT to flag

- A rename that already has a matching `moved` block anywhere in the configuration (often `moved.tf`).
- `count` used as an on/off switch (`var.enabled ? 1 : 0`) or for identical, stateless replicas.
- Sensitive outputs that contain only identifiers (endpoint, ARN, port, username without password).
- Provider-managed secrets (`manage_master_user_password = true`) and references to a secret's ARN or name rather than its value.
- A feature at or below the declared floor, or a floor raised in the same PR.
- Old, universally available features (`try()`, `for_each`, `templatefile`) when no floor is declared.
- Exact provider pins in production root modules.
- Ingress from `0.0.0.0/0` to 80/443 on an internet-facing load balancer.
- Hardcoded IDs of resources owned outside this repository when no data source can find them (say so instead).
- Formatting and naming with no consequence; generic logic errors with no check here.
- Anything that needs `init`, `plan` or `apply` to confirm.

## References (read on demand)

- `references/code-patterns.md`: `count`/`for_each`, `moved` patterns, version management.
- `references/security-compliance.md`: secrets, `write_only`/`ephemeral`, scanners.
- `references/state-management.md`: backends, locking, safe destroy, migration.

These are reproduced from the source skill and are written for authoring;
the checks above are the review criteria.

## License and attribution

Apache License 2.0. Derived from **terraform-skill** by **Anton Babenko**
(https://github.com/antonbabenko/terraform-skill, v1.17.1, © 2026 Anton Babenko),
adapted into a PR-review variant by the PR Agent Pro Team and restructured into
quotable checks for steering mode. The reference files under `references/` are
reproduced from the source project under the same license.
