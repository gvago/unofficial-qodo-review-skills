# Evaluation: lean-implementation-review

Author-side material for checking the lens. Nothing here belongs in a reviewed
repository: copy only `skills/lean-implementation-review/` there.

## What is tested

Each language has a base service and two patches that add the same feature:

- `wasteful.patch` does extra work and adds code it does not need,
- `lean.patch` does the same job without it.

The two patches are **behaviour-identical**: each oracle runs one patched
service against mocked database, flag and HTTP services (the mocks return only
the rows matching the requested company, IDs and year), and `compare.py`
checks that both patches give the same response or error in every scenario.
So any finding on the wasteful patch is either a lens finding or noise; there is
no real bug for a general reviewer to find. The oracle also counts calls, which
shows the extra cost (for example 3 DB / 3 flag / 2 HTTP calls per summary
request against 2 / 1 / 1).

`cases.json` lists the expected findings per case and the check (L1–L10) behind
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
# Python: apply each patch to its own copy of fixtures/python/base, then
python3 fixtures/python/oracle.py <wasteful-copy> > wasteful.json
python3 fixtures/python/oracle.py <lean-copy> > lean.json
python3 fixtures/compare.py wasteful.json lean.json

# TypeScript: apply a patch to a copy of fixtures/typescript/base, compile with tsc to <out>,
# replace <out>/db/pool.js with:
#   export const pool = { query: (...a) => globalThis.__pool(...a) };
# add {"type":"module"} as <out>/package.json, then
node fixtures/typescript/oracle.mjs <out> > wasteful.json   # repeat for the lean build
python3 fixtures/compare.py wasteful.json lean.json
```

`compare.py` fails on any difference in responses or errors and prints the call
counts, which are expected to differ.
