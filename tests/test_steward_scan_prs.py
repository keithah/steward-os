"""Scanner hardening tests: comment escaping, repository validation, fail-closed exits."""

import sys
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
