import hashlib
import io
import json
import unittest
from unittest.mock import patch

import deploy_agent as agent


class DeploymentCheckTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("sys.stdout", new_callable=io.StringIO))
        self.images = {s: f"ghcr.io/{agent.REPO.lower()}-{s}@sha256:" + "a" * 64
                       for s in agent.SERVICES}
        self.data = dict(schema=1, environment="prod", repository=agent.REPO.lower(),
                         commit="b" * 40, tree="c" * 40, run_id="42", attempt="1", images=self.images)
        self.release = dict(tag_name="prod-42-1", target_commitish="b" * 40, draft=False,
                            prerelease=False, assets=[dict(name="prod-manifest.json")])
        self.run = dict(head_branch="release_prod", head_sha="b" * 40, conclusion="success",
                        event="workflow_dispatch", path=".github/workflows/deploy-prod.yml")

    def verify(self, corrupt=False):
        raw = json.dumps(self.data).encode()
        self.release["assets"][0]["digest"] = "sha256:" + hashlib.sha256(raw).hexdigest()
        with patch("deploy_agent.download", side_effect=[raw + b" " if corrupt else raw,
                                                       json.dumps(self.run).encode()]):
            return agent.verified_images("prod", self.release)

    def test_successful_prod(self):
        self.assertEqual(self.verify(), self.images)

    def test_corrupted_asset(self):
        with self.assertRaises(ValueError):
            self.verify(corrupt=True)

    def test_wrong_environment_or_repo(self):
        for field, value in (("environment", "dev"), ("repository", "other/project"), ("run_id", "2")):
            with patch.dict(self.data, {field: value}), self.assertRaises(ValueError):
                self.verify()

    def test_wrong_workflow(self):
        for field, value in (("event", "push"), ("head_sha", "d" * 40), ("conclusion", "failure")):
            with patch.dict(self.run, {field: value}), self.assertRaises(ValueError):
                self.verify()

    def test_reject_unpinned_or_foreign_images(self):
        for value in ("ghcr.io/other/project:latest", self.images["db"]):
            with patch.dict(self.images, frontend=value), self.assertRaises(ValueError):
                self.verify()

    def test_ignore_drafts_and_other_environments(self):
        entries = [dict(self.release, draft=True), dict(self.release, tag_name="dev-43-1"), self.release]
        with patch("deploy_agent.download", return_value=json.dumps(entries)):
            self.assertEqual(list(agent.latest(["prod"])), [("prod", self.release)])

    def test_check_only(self):
        with patch("deploy_agent.running_images", return_value={}), patch("subprocess.run") as docker:
            agent.compare("prod", self.images)
            docker.assert_not_called()

    def test_pull_only_missing_image(self):
        with patch("deploy_agent.running_images", return_value={"db": self.images["db"]}), \
                patch("subprocess.run") as docker:
            docker.return_value.returncode = 1
            agent.compare("prod", self.images, pull=True)
            self.assertEqual([c.args[0] for c in docker.call_args_list], [
                ["docker", "image", "inspect", self.images["frontend"]],
                ["docker", "pull", self.images["frontend"]],
                ["docker", "image", "inspect", self.images["backend"]],
                ["docker", "pull", self.images["backend"]],
            ])
