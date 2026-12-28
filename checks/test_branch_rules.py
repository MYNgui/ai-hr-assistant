import unittest

from branch_rules import validate


class BranchRulesTest(unittest.TestCase):
    def test_topics(self):
        for kind in ("feature", "bugfix", "chore", "refactor", "docs", "test"):
            with self.subTest(kind=kind):
                validate(f"{kind}/3-branch-governance", "release_dev", True)
        validate("docs/42-readme", "release_dev", False)

    def test_promotions_and_back_merges(self):
        for lower, upper in (("release_dev", "release_sit"), ("release_sit", "release_stg"),
                             ("release_stg", "release_prod")):
            validate(lower, upper, True)
            validate(upper, lower, True)

    def test_hotfix(self):
        validate("hotfix/12-fix-login", "release_prod", True)

    def test_invalid_routes(self):
        for source, target in (
            ("feature/4-login", "release_prod"),
            ("test/4-login", "release_sit"),
            ("release_dev", "release_stg"),
            ("release_prod", "release_dev"),
            ("release_sit", "release_sit"),
            ("hotfix/5-fix", "release_dev"),
            ("release_stg", "main"),
        ):
            with self.subTest(source=source, target=target), self.assertRaises(ValueError):
                validate(source, target, True)

    def test_untrusted_release_sources(self):
        for source in ("release_stg", "hotfix/5-fix"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                validate(source, "release_prod", False)

    def test_invalid_names(self):
        for source in ("other/3-task", "feature/task", "docs/0-task", "test/1-", "chore/3-A",
                       "feature/1-a/b", "feature/1-a--b", "bugfix/1-$(whoami)"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                validate(source, "release_dev", True)
