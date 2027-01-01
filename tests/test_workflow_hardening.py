"""Static regression contracts for least-privilege repository automation."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github/workflows"


def workflow(name):
    return (WORKFLOWS / name).read_text(encoding="utf-8")


class WorkflowHardeningTests(unittest.TestCase):
    def test_manual_audit_does_not_expose_secrets_or_request_review(self):
        audit = workflow("automated-audit-review-approve.yml")
        self.assertNotIn("secrets.", audit)
        self.assertNotRegex(audit, r"(?m)^\s*(?:pull-requests|issues|contents): write")
        self.assertNotIn("gh pr review", audit)
        self.assertNotIn("post-review-comment.sh", audit)

    def test_audit_resolves_exact_open_head_and_never_executes_pr_scripts(self):
        audit = workflow("automated-audit-review-approve.yml")
        self.assertIn('select(.state == "open") | .head.sha', audit)
        self.assertIn("persist-credentials: false", audit)
        self.assertIn("git rev-parse HEAD", audit)
        self.assertNotIn("python3 scripts/", audit)
        self.assertNotIn("pull_request_target:", audit)

    def test_hygiene_report_is_credential_free_and_has_no_write_perms(self):
        hygiene = workflow("auto-fix-open-prs.yml")
        self.assertNotIn("secrets.", hygiene)
        self.assertNotRegex(hygiene, r"(?m)^\s*(?:pull-requests|issues|contents): write")
        self.assertNotIn("actions/checkout", hygiene)
        self.assertIn("pulls?state=open", hygiene)

    def test_template_sync_only_dry_runs_on_main(self):
        sync = workflow("template-sync.yml")
        self.assertIn("github.ref == 'refs/heads/main'", sync)
        self.assertIn("python3 scripts/sync_template.py --dry-run", sync)
        self.assertNotRegex(sync, r"(?m)^\s*(?:pull-requests|issues|contents): write")
        self.assertIn("persist-credentials: false", sync)
        self.assertNotRegex(sync, r"\bgit (?:push|commit|switch)\b|\bgh pr create\b")

    def test_review_request_gate_remains_independent_and_metadata_only(self):
        gate = workflow("request-independent-review.yml")
        self.assertNotIn("actions/checkout", gate)
        self.assertNotIn("gh pr review", gate)
        self.assertIn("verify-independent-approval:", gate)
        self.assertIn('.state == "APPROVED"', gate)
        self.assertIn(".commit_id == $sha", gate)

    def test_codeql_init_and_analyze_use_same_pin(self):
        codeql = workflow("codeql.yml")
        pins = re.findall(r"github/codeql-action/(?:init|analyze)@([0-9a-f]{40})", codeql)
        self.assertEqual(len(pins), 2)
        self.assertEqual(pins[0], pins[1])

    def test_dependabot_groups_codeql_actions(self):
        config = (ROOT / ".github/dependabot.yml").read_text(encoding="utf-8")
        self.assertIn("groups:", config)
        self.assertIn("github/codeql-action*", config)
