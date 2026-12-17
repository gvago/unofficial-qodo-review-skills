# Evaluation: lean-implementation-review

Author-side material for checking the lens. Nothing here belongs in a reviewed
repository: copy only `skills/lean-implementation-review/` there.

## What is tested

Each language has a base service and two patches that add the same feature:

- `wasteful.patch` does extra work and adds code it does not need,
- `lean.patch` does the same job without it.

The two patches are **behaviour-identical**: the oracle runs both against
mocked database, flag and HTTP services and compares every response and error.
So any finding on the wasteful patch is either a lens finding or noise; there is
no real bug for a general reviewer to find. The oracle also counts calls, which
shows the extra cost (for example 3 DB / 3 flag / 2 HTTP calls per summary
request against 2 / 1 / 1).

`cases.json` lists the expected findings per case and the check (L1–L9) behind
each.

## How to run

1. Create two repositories with identical code and settings: a **lens repo**
   with `skills/lean-implementation-review/` on its default branch, and a
   **control repo** without it. Commit the fixture `base/` to both.
2. Import the skill in Qodo and set it to **steering** (Review standards →
   Skills → Applied as), scoped to the lens repo only. Keep the
   `.pr_agent.toml` from `fixtures/typescript/base/` in both repos.
3. For each repetition, create a fresh branch, apply one patch, and open a PR
   with the same title and description in each repo. Use a new branch per
   repetition.
4. Score each expected item per run, and adjudicate every extra finding.

Oracles:

```bash
# Python: apply a patch to a copy of fixtures/python/base, then
python3 fixtures/python/oracle.py <copy>

# TypeScript: apply a patch to a copy of fixtures/typescript/base, compile with tsc to <out>,
# replace <out>/db/pool.js with:
#   export const pool = { query: (...a) => globalThis.__pool(...a) };
# add {"type":"module"} as <out>/package.json, then
node fixtures/typescript/oracle.mjs <out>
```

Run the oracle on both patches and diff the outputs: responses must match,
call counts may differ.
