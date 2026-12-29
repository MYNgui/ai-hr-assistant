import unittest
from unittest.mock import call, patch

import registry


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.tags = registry.image_tags("MYNgui/ai-hr-assistant", "a" * 40)
        self.digest = "sha256:" + "b" * 64
        self.images = {key: tag.split(":")[0] + "@" + self.digest for key, tag in self.tags.items()}
        self.run = self.enterContext(patch("registry.subprocess.run"))
        self.verify = self.enterContext(patch("registry.verify"))
        self.inspect = self.enterContext(patch("registry.output", return_value="Digest:  " + self.digest))

    def test_publish_verified_images(self):
        self.assertEqual(self.tags["db"], "ghcr.io/myngui/ai-hr-assistant-db:tree-" + "a" * 40)
        self.assertEqual(registry.release("refs/heads/release_dev", self.tags), self.images)
        self.verify.assert_called_once_with(images=self.tags)
        self.assertEqual(self.run.call_args_list, [
            call(["docker", "push", tag], check=True) for tag in self.tags.values()
        ])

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
