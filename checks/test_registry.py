import io
import subprocess
import unittest
from unittest.mock import call, patch

import registry


class RegistryTest(unittest.TestCase):
    def setUp(self):
        # Simulated GHCR errors must not create warning annotations in Actions.
        self.enterContext(patch("sys.stdout", new_callable=io.StringIO))
        self.tags = registry.image_tags("MYNgui/ai-hr-assistant", "a" * 40)
        self.digest = "sha256:" + "b" * 64
        self.images = {key: tag.split(":")[0] + "@" + self.digest for key, tag in self.tags.items()}
        self.run = self.enterContext(patch("registry.subprocess.run"))
        self.run.return_value = subprocess.CompletedProcess([], 0, "digest: sha256:abc")
        self.sleep = self.enterContext(patch("time.sleep"))
        self.verify = self.enterContext(patch("registry.verify"))
        self.inspect = self.enterContext(patch("registry.output", return_value="Digest:  " + self.digest))

    def test_prod_manifest_contains_only_release_metadata_and_verified_images(self):
        env = dict(GITHUB_REF="refs/heads/release_prod", GITHUB_EVENT_NAME="workflow_dispatch",
                   GITHUB_REPOSITORY="MYNgui/ai-hr-assistant", GITHUB_SHA="c" * 40,
                   GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="2", GHCR_TOKEN="unused")
        self.assertEqual(registry.release_manifest(env, "a" * 40, self.images), {
            "schema": 1, "environment": "prod", "repository": "myngui/ai-hr-assistant",
            "commit": "c" * 40, "tree": "a" * 40, "run_id": "42", "attempt": "2",
            "images": self.images,
        })
        for invalid in (self.tags, {"frontend": self.images["frontend"]},
                        dict(self.images, db=self.images["backend"])):
            with self.assertRaises(ValueError):
                registry.release_manifest(env, "a" * 40, invalid)

    def test_nonprod_manifests_follow_the_release_branch(self):
        for stage in ("dev", "sit", "stg"):
            for event in ("push", "workflow_dispatch"):
                env = dict(GITHUB_REF=f"refs/heads/release_{stage}", GITHUB_EVENT_NAME=event,
                           GITHUB_REPOSITORY="MYNgui/ai-hr-assistant", GITHUB_SHA="c" * 40,
                           GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="1")
                manifest = registry.release_manifest(env, "a" * 40, self.images)
                self.assertEqual(manifest["environment"], stage)
                self.assertEqual(manifest["images"], self.images)

    def test_manifest_rejects_invalid_triggers(self):
        for ref, event in (("release_dev", "pull_request"), ("release_prod", "push"),
                           ("feature/19-test", "workflow_dispatch"), ("release_test", "push")):
            with self.assertRaises(ValueError):
                registry.release_manifest({"GITHUB_REF": "refs/heads/" + ref, "GITHUB_EVENT_NAME": event},
                                       "a" * 40, self.images)

    def test_publish_verified_images(self):
        self.assertEqual(self.tags["db"], "ghcr.io/myngui/ai-hr-assistant-db:tree-" + "a" * 40)
        self.assertEqual(registry.release("refs/heads/release_dev", self.tags), self.images)
        self.verify.assert_called_once_with(images=self.tags)
        self.assertEqual(self.run.call_args_list, [
            call(["docker", "push", tag], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                 text=True) for tag in self.tags.values()
        ])
        self.sleep.assert_not_called()

    def test_retries_only_failed_push_after_layer_upload(self):
        ok = self.run.return_value
        denied = subprocess.CompletedProcess([], 1, "abc: Pushed\nerror from registry: denied\ndenied\n")
        self.run.side_effect = [ok, denied, ok, ok]
        registry.release("refs/heads/release_dev", self.tags)
        self.verify.assert_called_once_with(images=self.tags)
        self.assertEqual([c.args[0][-1] for c in self.run.call_args_list],
                         [self.tags[s] for s in ("frontend", "backend", "backend", "db")])
        self.sleep.assert_called_once_with(10)

    def test_persistent_denial_stops_before_inspection(self):
        self.run.return_value = subprocess.CompletedProcess([], 1, "abc: Layer already exists\ndenied\n")
        with self.assertRaises(subprocess.CalledProcessError):
            registry.release("refs/heads/release_dev", self.tags)
        self.assertEqual(self.run.call_count, 3)
        self.assertEqual(self.sleep.call_args_list, [call(10), call(30)])
        self.inspect.assert_not_called()

    def test_immediate_denial_or_unrelated_failure_is_not_retried(self):
        for message in ("error from registry: denied", "abc: Pushed\ninvalid manifest"):
            with self.subTest(message=message):
                self.run.reset_mock()
                self.run.return_value = subprocess.CompletedProcess([], 1, message)
                with self.assertRaises(subprocess.CalledProcessError):
                    registry.release("refs/heads/release_dev", self.tags)
                self.run.assert_called_once()
                self.sleep.assert_not_called()

    def test_failed_verification_never_pushes(self):
        self.verify.side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            registry.release("refs/heads/release_dev", self.tags)
        self.run.assert_not_called()

    def test_promotions_pull_exact_digests(self):
        for stage in ("sit", "stg", "prod"):
            self.run.reset_mock()
            self.verify.reset_mock()
            registry.release("refs/heads/release_" + stage, self.tags)
            self.assertEqual(self.run.call_args_list, [
                call(["docker", "pull", image], check=True) for image in self.images.values()
            ])
            self.verify.assert_called_once_with(images=self.images, prebuilt=True)

    def test_invalid_digest_stops_promotion(self):
        self.inspect.return_value = "Digest: sha256:abc"
        with self.assertRaises(ValueError):
            registry.release("refs/heads/release_sit", self.tags)
        self.run.assert_not_called()
        self.verify.assert_not_called()

    def test_topic_branch_cannot_publish(self):
        with self.assertRaises(ValueError):
            registry.release("refs/heads/chore/12-ghcr-images", self.tags)
        self.run.assert_not_called()
