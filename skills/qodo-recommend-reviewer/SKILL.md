---
name: qodo-recommend-reviewer
description: "Use when asked to recommend, suggest, or auto-assign a PR reviewer from past PR history, or to set up a CI job that requests a reviewer based on who has changed the same files before, using Qodo's indexed merged-PR history. Not for reviewing the code in a pull request."
license: Apache-2.0
metadata:
  author: gvago
  variant: workflow
  version: 0.1.0
---

# qodo-recommend-reviewer

Requests a reviewer for a pull request: the person who authored the most merged PRs that touched the same files, according to Qodo's PR history index.

Unofficial demo. Not a Qodo product feature.

## How it works

1. List the files the PR changes (`gh pr diff --name-only`, first 20).
2. For each file, ask Qodo which merged PRs touched it (`qodo read pull-request by-file`).
3. Count the authors of those PRs. Drop the PR author and bots.
4. Request the top candidate. If GitHub refuses (no access anymore), try the next one, up to 3.

Files with no history (new files) are skipped. Any other Qodo error stops the job with a non-zero exit, so a bad key never looks like "no history".

## Run it by hand

```bash
qodo tools --refresh                       # once per machine: loads the tool catalog
skills/qodo-recommend-reviewer/scripts/recommend.sh owner/repo 123 --dry-run
```

`--dry-run` prints the candidates and requests nobody. Drop it to request the reviewer.

Script regression checks (Python 3, Bash and jq; no credentials or network):
```bash
python3 skills/qodo-recommend-reviewer/scripts/test_recommend.py
```

Needs `gh` (logged in), `jq`, and the Qodo CLI logged in to the same Qodo workspace that indexes the repo.

## Setup

The workflow `.github/workflows/recommend-reviewer.yml` ships disabled: it skips every PR until step 4 is done. No key is stored in this repo.

1. **Check the repo is indexed.** Qodo must have indexed the repo's merged PRs. From a machine logged in to Qodo:
   ```bash
   qodo read pull-request by-file --repo owner/repo --file-path README.md --limit 3 --json
   ```
   A list of PRs confirms indexed history for that file. `MT-NOT-FOUND` means no indexed history for the path; check a known previously changed file before asking the admin to verify indexing.
2. **Copy two files** into the client repo, keeping the paths:
   - `.github/workflows/recommend-reviewer.yml`
   - `skills/qodo-recommend-reviewer/scripts/recommend.sh` (keep it executable)
3. **Obtain a Qodo API key** for CI through the client's approved Qodo credential process, owned by a service account rather than a person if the client has one. To authenticate the CLI with a 90-day key:
   ```bash
   qodo login --expires-in-days 90 --no-browser
   ```
   Login authenticates the CLI; it does not necessarily display an exportable key. Obtain the CI key through the admin's approved process rather than copying credential files. `qodo whoami` prints the SDK base URL, e.g. `https://sdk.<deployment>`. For a self-hosted deployment, use that deployment's own login command and URL from its admin. The workflow's pinned CLI download is the public distribution; self-hosted clients must use their administrator's approved distribution and checksum instead if required.
4. **Add the key to the client repo** (Settings → Secrets and variables → Actions):
   - Secret `QODO_API_KEY` = the key from step 3
   - Variable `QODO_BASE_URL` = the SDK base URL from step 3

   Or with `gh`:
   ```bash
   gh secret set QODO_API_KEY -R owner/repo        # paste the key when prompted
   gh variable set QODO_BASE_URL -R owner/repo --body "https://sdk.<deployment>"
   ```
5. **Test it.** Merge the workflow and script into the default branch first (`pull_request_target` runs trusted base-branch code). Open a non-draft PR that edits a file with history from another person. The **Recommend and request reviewer** step should log `Candidates, best first:` and `Requested @<login>`, and the reviewer appears on the PR. No eligible history is a successful no-op; failure to request every candidate fails the job.

### Notes for the client

- **Trigger:** runs once when a PR is opened or marked ready for review. It does not re-run on every push.
- **Security:** uses `pull_request_target` so fork PRs can run it, but it only runs the base branch's code. The PR's code is never checked out, so a PR cannot read the Qodo key.
- **Permissions:** the default `GITHUB_TOKEN` with `pull-requests: write`. Only people with access to the repo can be requested.
- **Pinned CLI:** version 2.11.2, verified by SHA-256. To upgrade, change the URL and checksum together.
- **Tuning:** `MAX_FILES` (default 20) caps how many changed files are looked up.

## Limits

- Ranks people who **wrote** PRs touching the files, not who **reviewed** them. Qodo's PR history index does not reliably record reviewers.
- Needs history from several people. On a single-author repo it recommends nobody.
- Uses up to 20 recent merged PRs per file, not exhaustive history; a PR touching several changed files contributes once per file. It does not evaluate availability or current ownership.
- Ignores `CODEOWNERS`. If the repo uses `CODEOWNERS`, GitHub still adds those owners as well.
