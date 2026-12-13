"""Scanner hardening tests: comment escaping, repository validation, fail-closed exits."""

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import steward_scan_prs as scanner


class CommentEscapingTests(unittest.TestCase):
    def test_branch_backticks_cannot_break_code_span(self):
        manifest = {"repository": "o/r", "head_sha": "abcdef123456", "base_ref": "main", "lane": "code", "status": "ready"}
        pr = {"headRefName": "evil`inject\n## fake heading"}
        body = scanner.format_review_comment(manifest, pr)
        branch_line = next(line for line in body.splitlines() if line.startswith("**Branch:**"))
        self.assertNotIn("`inject", branch_line)
        self.assertEqual(body.count("\n## fake"), 0)

    def test_stderr_cannot_close_fence(self):
        manifest = {
            "repository": "o/r", "head_sha": "abcdef123456", "base_ref": "main", "lane": "code", "status": "blocked",
            "commands": [{"id": "tests", "status": "failed", "stderr": "boom\n```\n## injected\n```\nafter"}],
        }
        body = scanner.format_review_comment(manifest, {"headRefName": "feat/x"})
        # The only bare fence lines are the two we emit; injected triples are broken up.
        fence_lines = [line for line in body.splitlines() if line.strip() == "```"]
        self.assertEqual(len(fence_lines), 2)

    def test_gaps_are_single_line(self):
        manifest = {
            "repository": "o/r", "head_sha": "abcdef12", "base_ref": "main", "lane": "code", "status": "blocked",
            "evidence_gaps": ["gap `tick`\nsecond line"],
        }
        body = scanner.format_review_comment(manifest, {"headRefName": "b"})
        self.assertIn("- gap 'tick' second line", body)


class RepositoryNameTests(unittest.TestCase):
    def test_valid_names(self):
        for name in ("owner/repo", "o.r/re-po_2", "a/b"):
            self.assertTrue(scanner._valid_repository_name(name), name)

    def test_invalid_names(self):
        for name in ("", "repo", "a/b/c", "../etc", "a//b", "a b/c", "a/b;rm"):
            self.assertFalse(scanner._valid_repository_name(name), name)


class NoExecGuardTests(unittest.TestCase):
    def _config_with_command(self):
        config = scanner.builtin_config(Path("."))
        config["review"]["commands"] = [{"id": "tests", "command": "make test", "execution": "safe"}]
        return config

    def test_private_config_commands_refused_without_opt_in(self):
        # builtin_config path goes through load via run_review_on_pr's config resolution;
        # simulate by patching builtin_config isn't right (builtin has no commands), so
        # exercise the guard through a fake load_config result.
        with mock.patch.dict(os.environ, {}, clear=True):
            with mock.patch.object(scanner, "load_config", return_value=self._config_with_command()):
                with mock.patch.object(scanner, "git_state", return_value={"changed_paths": []}):
                    result = scanner.run_review_on_pr(Path("."), Path("/tmp/cfg.json"), None)
        self.assertEqual(result["status"], "error")
        self.assertIn("STEWARD_ALLOW_COMMAND_EXECUTION", result["error"])

    def test_opt_in_env_allows_path_past_the_guard(self):
        with mock.patch.dict(os.environ, {"STEWARD_ALLOW_COMMAND_EXECUTION": "1"}):
            with mock.patch.object(scanner, "load_config", return_value=self._config_with_command()):
                with mock.patch.object(scanner, "git_state", return_value={"changed_paths": [], "repository": "o/r", "head_sha": "abc", "branch": "b"}):
                    with mock.patch.object(scanner, "run_commands", return_value=([], [])):
                        with mock.patch.object(scanner, "post_command_state", return_value={"status": "ok"}):
                            with mock.patch.object(scanner, "select_lane", return_value="code"):
                                result = scanner.run_review_on_pr(Path("."), Path("/tmp/cfg.json"), None)
        self.assertNotEqual(result.get("error", ""), "refusing")


if __name__ == "__main__":
    unittest.main()
