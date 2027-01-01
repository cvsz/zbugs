"""Static contract tests for the independent-review workflow and rollout script."""

import os
import json
import re
import textwrap
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github/workflows/request-independent-review.yml").read_text(
    encoding="utf-8"
)
ROLLOUT = (ROOT / "scripts/rollout-independent-review.sh").read_text(encoding="utf-8")


class IndependentReviewWorkflowTests(unittest.TestCase):
    def test_verification_is_refreshed_on_head_updates(self):
        self.assertIn("synchronize", WORKFLOW)
        self.assertIn("pull_request_review:", WORKFLOW)
        self.assertIn("[submitted, dismissed]", WORKFLOW)

    def test_gate_requires_a_distinct_reviewer_on_the_exact_head(self):
        self.assertIn("verify-independent-approval:", WORKFLOW)
        self.assertIn("vars.INDEPENDENT_REVIEWER", WORKFLOW)
        self.assertIn("HEAD_SHA:", WORKFLOW)
        self.assertIn('.state == "APPROVED"', WORKFLOW)
        self.assertIn(".commit_id == $sha", WORKFLOW)
        self.assertIn("PR_AUTHOR", WORKFLOW)
        self.assertNotIn("policedbc", WORKFLOW)
        self.assertNotIn("actions/checkout", WORKFLOW)

    def test_permissions_are_scoped_and_rollout_skips_mirrors(self):
        self.assertIn("pull-requests: read", WORKFLOW)
        self.assertNotIn("pull-requests: write", WORKFLOW)
        self.assertNotIn("pull_request_target:", WORKFLOW)
        self.assertNotIn("request-review:", WORKFLOW)
        self.assertIn("pull_request:", WORKFLOW)
        self.assertNotIn("gh api --method POST", WORKFLOW)
        self.assertIn("verify_live_head", WORKFLOW)
        self.assertIn("mirror_url", ROLLOUT)
        self.assertIn("OWNER=", ROLLOUT)
        self.assertNotIn(chr(92) + "$" + "{", ROLLOUT)
        self.assertNotIn(chr(92) + "$" + "{{", WORKFLOW)
        self.assertIn('cp "$SOURCE_WORKFLOW" "$WORKFLOW"', ROLLOUT)
        self.assertIn("INDEPENDENT_REVIEWER", ROLLOUT)
        self.assertNotIn("REVIEWER:-policedbc", ROLLOUT)

    def test_actual_readonly_gate_fails_closed(self):
        """Run the real shell steps against synthetic read-only API responses."""
        steps = [
            textwrap.dedent(x)
            for x in re.findall(r"run: \|\n((?:          .*\n)+)", WORKFLOW)
        ]
        self.assertEqual(len(steps), 2)
        sha = "a" * 40
        live = {"state": "open", "draft": False, "head": {"sha": sha},
                "user": {"login": "author"}}
        approval = {"user": {"login": "reviewer"}, "state": "APPROVED",
                    "commit_id": sha, "submitted_at": "2026-01-01T00:00:00Z", "id": 1}
        cases = [
            ("exact", live, [approval], "reviewer", True),
            ("missing", live, [], "reviewer", False),
            ("wrong reviewer", live, [dict(approval, user={"login": "other"})], "reviewer", False),
            ("stale", live, [dict(approval, commit_id="b" * 40)], "reviewer", False),
            ("dismissed", live, [dict(approval, state="DISMISSED")], "reviewer", False),
            ("changes", live, [approval, dict(approval, id=2, state="CHANGES_REQUESTED")],
             "reviewer", False),
            ("drift", dict(live, head={"sha": "b" * 40}), [approval], "reviewer", False),
            ("draft", dict(live, draft=True), [approval], "reviewer", False),
            ("closed", dict(live, state="closed"), [approval], "reviewer", False),
            ("self", live, [dict(approval, user={"login": "author"})], "author", False),
            ("missing var", live, [approval], "", False),
            ("malformed response", live, None, "reviewer", False),
            ("comment after approval", live, [approval, dict(approval, id=2, state="COMMENTED")], "reviewer", False),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            gh = Path(tmp) / "gh"
            gh.write_text(
                "#!/usr/bin/env python3\n"
                "import os, sys\n"
                "args = sys.argv[1:]\n"
                "if args[0] != 'api' or any(a in ('POST', 'PUT', 'PATCH', 'DELETE') for a in args): raise SystemExit(77)\n"
                "print(os.environ['REVIEWS'] if args[-1].endswith('/reviews') else os.environ['LIVE'])\n"
            )
            gh.chmod(0o755)
            for name, state, reviews, reviewer, expected in cases:
                with self.subTest(case=name):
                    env = {**os.environ, "PATH": tmp + os.pathsep + os.environ["PATH"],
                           "PR_AUTHOR": "author", "REVIEWER": reviewer, "HEAD_SHA": sha,
                           "GH_REPO": "fixture/repo", "PR_NUMBER": "1",
                           "LIVE": json.dumps(state), "REVIEWS": json.dumps([reviews])}
                    code = subprocess.run(["bash", "-c", "set -e\n" + "\n".join(steps)],
                                          env=env, capture_output=True, text=True,
                                          check=False).returncode
                    self.assertEqual(code == 0, expected)

    def test_rollout_uses_authenticated_clone_for_private_repositories(self):
        self.assertIn(
            'gh repo clone "$repo" "$repo_dir" -- --depth 1 --branch "$base"', ROLLOUT
        )
        self.assertNotIn(
            'git clone --quiet --depth 1 --branch "$base" "https://github.com/$repo.git"',
            ROLLOUT,
        )

    def test_rollout_executes_authenticated_clone_for_private_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp = Path(tmp)
            bin_dir = temp / "bin"
            bin_dir.mkdir()
            call_log = temp / "calls.log"
            gh = bin_dir / "gh"
            gh.write_text(
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n"
                'printf \'%s\\n\' "$*" >> "$CALL_LOG"\n'
                'if [[ "$1" == api && "$2" == users/cvsz ]]; then printf \'User\\n\'; exit 0; fi\n'
                'if [[ "$1" == api && "$2" == --paginate ]]; then printf \'cvsz/private-repo\\tmain\\tfalse\\tfalse\\tfalse\\t\\n\'; exit 0; fi\n'
                'if [[ "$1" == api && "$2" == repos/cvsz/private-repo/collaborators/policedbc/permission ]]; then printf \'admin\\n\'; exit 0; fi\n'
                'if [[ "$1" == api ]]; then case "$2" in repos/cvsz/private-repo/contents/*|repos/cvsz/private-repo/branches/*) exit 1 ;; esac; fi\n'
                'if [[ "$1" == repo && "$2" == clone ]]; then mkdir -p "$4"; exit 0; fi\n'
                'if [[ "$1" == pr && "$2" == create ]]; then exit 0; fi\n'
                "exit 0\n",
                encoding="utf-8",
            )
            gh.chmod(0o755)
            git = bin_dir / "git"
            git.write_text(
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n"
                'printf \'git %s\\n\' "$*" >> "$CALL_LOG"\n',
                encoding="utf-8",
            )
            git.chmod(0o755)

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}{os.pathsep}{env.get('PATH', '')}",
                    "OWNER": "cvsz",
                    "REVIEWER": "policedbc",
                    "APPLY": "1",
                    "CALL_LOG": str(call_log),
                }
            )
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/rollout-independent-review.sh")],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            calls = call_log.read_text(encoding="utf-8")
            self.assertIn("repo clone cvsz/private-repo", calls)
            self.assertIn("--depth 1 --branch main", calls)
            self.assertNotIn("git clone", calls)
            self.assertIn("PR CREATED cvsz/private-repo", result.stdout)

    def test_rollout_selects_user_or_organization_repository_endpoint(self):
        self.assertIn("owner_type=", ROLLOUT)
        self.assertIn("Organization)", ROLLOUT)
        self.assertIn("orgs/$OWNER/repos?per_page=100&type=all", ROLLOUT)
        self.assertIn("users/$OWNER/repos?per_page=100&type=owner", ROLLOUT)


if __name__ == "__main__":
    unittest.main()
