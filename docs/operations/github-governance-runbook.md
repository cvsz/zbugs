# GitHub Repository Governance Runbook

This runbook records the remaining repository-owner actions. The GitHub connector used for this implementation can read repository settings and manage pull requests/files, but does not expose repository visibility or branch-protection mutation operations.

## Current verified state

- Repository: `cvsz/zbugs`
- Visibility: Public
- Default branch: `main`
- Branch API: `protected=false`
- Required status checks: disabled
- Independent reviewer: `policedbc` is a Write collaborator and is requested on PR #6
- PR #6: Ready for Review; no approval recorded
- Independent review gate workflow: run reports `startup_failure` with no jobs

## Owner actions — P0

1. Change repository visibility to Private if this repository is intended to hold ZEAZDEV proprietary source and business requirements.
2. Review and correct `LICENSE` and copyright ownership. Do not assume MIT licensing is approved for all contributed material.
3. In Settings → Secrets and variables → Actions → Variables, set `INDEPENDENT_REVIEWER=policedbc`.
4. Diagnose why `.github/workflows/request-independent-review.yml` is producing a `startup_failure` with zero jobs. Confirm Actions are enabled and inspect repository/org Actions policy and workflow execution restrictions.
5. In Settings → Rules → Rulesets (or Branches → Branch protection rules), create a rule targeting `main`:
   - Require a pull request before merging.
   - Require at least one approval.
   - Require review from Code Owners.
   - Dismiss stale approvals when new commits are pushed.
   - Require approval of the most recent reviewable push where supported.
   - Require status checks: `repository-baseline`, `dependency-review`, `Analyze GitHub Actions`, `api`, `database-migrations`, and `storefront`.
   - Add `verify-independent-approval` only after its workflow is repaired and the check is observed on a real PR.
   - Require branches to be up to date if merge queue/CI capacity supports it.
   - Block force pushes and branch deletion.
6. Ensure administrators do not bypass the policy except through a documented emergency process. Never bypass review or required checks for PR #6.
7. Verify the rule by reading back the active ruleset/branch protection and by testing a non-privileged PR; do not rely on the UI toggle alone.
8. Enable Secret Scanning, Push Protection, Dependabot alerts and security updates where available.

## Exact-head merge gate

PR #6 head at the time this runbook was added: `fb33c7dc17707cd72b9cd9d0c14b0da8d0ef8259`.

All observed checks passed on that SHA:
- `repository-baseline`
- `dependency-review`
- `Analyze GitHub Actions`
- `api`
- `database-migrations`
- `storefront`

This does not substitute for Independent Review, active branch protection, legal/IP review, or production verification.

## Do not enable production commerce until

- Seller identity and authority to sell are documented.
- Product IP/brand/media usage rights are documented.
- Product specs, safety, certifications, warranty and returns are verified.
- Price, currency, taxes, inventory/preorder capacity, shipping origin, destinations, carrier and rates are configured.
- Payment merchant account and provider eligibility are verified.
- Authentication, admin RBAC/MFA, checkout, payment verification, webhook idempotency, refund controls, fulfillment and customer privacy controls are implemented and tested.
- Production secrets, TLS, network isolation, monitoring, encrypted backup, restore drills, incident response and rollback are verified.
