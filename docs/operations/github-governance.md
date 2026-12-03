# GitHub Governance Setup

## Verified repository identities

- Repository: `cvsz/zbugs`
- Default branch: `main`
- Repository owner/maintainer: `cvsz`
- Independent reviewer: `policedbc` (repository permission verified as `write` on 2026-12-03)

## Configure the independent reviewer variable

Run from an authenticated GitHub CLI session with repository administration permission:

```bash
gh variable set INDEPENDENT_REVIEWER --body policedbc --repo cvsz/zbugs
gh variable list --repo cvsz/zbugs
```

The repository workflow `.github/workflows/request-independent-review.yml` requires this variable. It requests review for non-draft PRs and checks that the latest review by the configured reviewer is APPROVED for the exact current PR head SHA. The workflow does not approve or merge PRs.

## Apply and verify branch protection

After setting the variable, run from a clean clone of the reviewed `main` branch:

```bash
gh auth status
make protect REPO=cvsz/zbugs BRANCH=main
make protect REPO=cvsz/zbugs BRANCH=main APPLY=1
make protect REPO=cvsz/zbugs BRANCH=main
```

The apply operation is intentionally not performed by the ChatGPT GitHub integration because its installation connection cannot access the branch-protection administration endpoint. The repository's Makefile administration script configures and verifies required checks, independent review, CODEOWNERS review, stale-review dismissal, latest-push approval, conversation resolution, admin enforcement, force-push/deletion restrictions, read-only Actions token permissions, and supported security settings.

## Required check names

- `repository-baseline`
- `Analyze GitHub Actions`
- `dependency-review`
- `verify-independent-approval`

Confirm each check has reported at least once before making it required. If a check name changes, update `scripts/github_admin.py` and this document together, then verify the exact check contexts from GitHub.

## Current limitations

- Branch protection could not be read through the connected GitHub integration (GitHub API returned 403 for the protected-branch endpoint); effective protection is therefore **unverified**.
- The repository variable `INDEPENDENT_REVIEWER` cannot be written or read through the currently available connector actions; its value is **unverified**.
- Repository visibility is currently public. Do not add proprietary source, customer data, credentials, or commercially sensitive material until the owner intentionally chooses the visibility and confirms it in GitHub settings.
- A successful CI run does not establish application production readiness.
