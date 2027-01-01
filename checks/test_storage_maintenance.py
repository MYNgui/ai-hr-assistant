import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import storage_maintenance as storage


def ref(service, digit="a"):
    return f"ghcr.io/myngui/ai-hr-assistant-{service}@sha256:" + digit * 64


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.ref = ref("frontend")
        self.image = {"Id": "id", "RepoTags": [self.ref], "RepoDigests": [self.ref]}

    def test_only_project_digests(self):
        self.assertTrue(storage.eligible(self.image, set(), set()))
        self.assertTrue(storage.eligible(dict(self.image, RepoTags=None), set(), set()))
        for fields in ({"RepoTags": ["local:latest"]}, {"RepoDigests": []},
                       {"RepoDigests": [self.ref, ref("backend")]},
                       {"RepoDigests": [self.ref.replace("myngui", "foreign")], "RepoTags": []}):
            self.assertFalse(storage.eligible(dict(self.image, **fields), set(), set()))

    def test_container_or_rollback_protected(self):
        for used, protected in [({"id"}, set()), ({self.ref}, set()), (set(), {self.ref})]:
            self.assertFalse(storage.eligible(self.image, used, protected))

    def test_saved_references(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(storage, "ROOT", Path(tmp)):
            current = "\n".join(ref(service) for service in ("frontend", "backend", "db"))
            previous = current.replace("sha256:a", "sha256:b")
            (Path(tmp) / "dev").mkdir()
            (Path(tmp) / "dev/.previous.yaml").write_text(previous)
            (Path(tmp) / "agent").mkdir()
            (Path(tmp) / "agent/.green.json").write_text(json.dumps(
                {"images": {"web": ref("frontend", "c"), "api": ref("backend", "c")}}))
            with patch.object(storage, "docker", return_value=current):
                protected = storage.protected_refs()
                self.assertTrue(set(previous.splitlines()) <= protected)
                self.assertIn(ref("frontend", "c"), protected)
            with patch.object(storage, "docker", return_value=""):
                with self.assertRaises(ValueError):
                    storage.protected_refs()

    def test_preview_recheck_and_removal(self):
        with patch.object(storage, "protected_refs", return_value=set()), \
             patch.object(storage, "inspect_image", return_value=self.image), \
             patch.object(storage, "container_images", return_value=set()) as used, \
             patch.object(storage, "docker", return_value=self.ref) as docker:
            storage.maintain(False)
            self.assertEqual(docker.call_count, 1)
            used.side_effect = [set(), {"id"}]
            storage.maintain(True)
            self.assertEqual(docker.call_count, 2)
            used.side_effect = None
            storage.maintain(True)
            docker.assert_called_with("image", "rm", "--no-prune", self.ref)
