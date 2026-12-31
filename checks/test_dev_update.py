import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import deploy


class DeployTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(deploy, "ROOT", self.root))
        self.root = self.root / "dev"
        self.root.mkdir()
        self.enterContext(patch("sys.stdout", new_callable=io.StringIO))
        self.old = {s: f"{s}@old" for s in ("frontend", "backend", "db")}
        self.new = {s: f"{s}@new" for s in self.old}
        self.file = self.root / "compose.override.yaml"
        self.file.write_text(json.dumps(self.old))
        self.running = self.enterContext(patch("deploy_agent.running_images", return_value=self.old))
        self.compose = self.enterContext(patch.object(deploy, "compose"))
        self.route = self.enterContext(patch.object(deploy, "check_route"))

    def test_preview_and_db_only_do_not_deploy(self):
        deploy.update("dev", "dev-1-1", self.new, False)
        deploy.update("dev", "dev-1-1", dict(self.old, db="db@new"), True)
        self.compose.assert_not_called()
        self.assertEqual(json.loads(self.file.read_text()), self.old)

    def test_app_update_keeps_database(self):
        deploy.update("dev", "dev-2-1", self.new, True)
        self.running.assert_called_with("dev")
        self.assertEqual(json.loads(self.file.read_text()), dict(self.new, db="db@old"))
        self.assertEqual(json.loads((self.root / ".previous.yaml").read_text()), self.old)
        up = self.compose.call_args.args
        self.assertIn("--no-deps", up)
        self.assertEqual(up[-2:], deploy.APPS)
        self.assertEqual(self.route.call_count, 2)

    def test_migration_failure_stops_before_up(self):
        self.compose.side_effect = [None, None, subprocess.CalledProcessError(1, "alembic")]
        with self.assertRaises(subprocess.CalledProcessError):
            deploy.update("dev", "dev-3-1", self.new, True)
        self.assertIn("--check-heads", self.compose.call_args.args)
        self.assertEqual(json.loads(self.file.read_text()), self.old)

    def test_bad_route_rolls_back_and_blocks_repeat(self):
        self.route.side_effect = [None, RuntimeError("bad route"), None]
        with self.assertRaisesRegex(RuntimeError, "bad route"):
            deploy.update("dev", "dev-4-1", self.new, True)
        self.assertEqual(self.compose.call_args.args[:3], ("dev", self.file, "up"))
        self.assertEqual(json.loads(self.file.read_text()), self.old)
        with self.assertRaisesRegex(RuntimeError, "previously failed"):
            deploy.update("dev", "dev-4-1", self.new, True)

    def test_stopped_stack_preserved(self):
        self.running.return_value = {}
        with patch("deploy_agent.latest") as latest:
            deploy.deploy("sit", True)
            latest.assert_not_called()
        self.compose.assert_not_called()

    def test_partial_stack_blocks_update(self):
        self.running.return_value = {"db": "db@old"}
        with self.assertRaises(RuntimeError):
            deploy.update("dev", "dev-5-1", self.new, True)
        self.compose.assert_not_called()

    def test_invalid_target(self):
        with self.assertRaises(ValueError):
            deploy.deploy("prod", True)
        with self.assertRaises(ValueError):
            deploy.update("sit", "stg-1-1", self.new, True)
        self.running.assert_not_called()

    def test_isolated_promotion(self):
        for stage in ("sit", "stg"):
            target = self.root.parent / stage
            target.mkdir()
            file = target / self.file.name
            file.write_text(json.dumps(self.old))
            release = {"tag_name": f"{stage}-1-1"}
            with patch("deploy_agent.latest", return_value=iter([(stage, release)])) as latest, \
                    patch("deploy_agent.verified_images", return_value=self.new) as verify:
                deploy.deploy(stage, True)
                latest.assert_called_once_with([stage])
                verify.assert_called_once_with(stage, release)
            self.assertEqual(self.compose.call_args.args[0], stage)
            self.route.assert_called_with(stage)
            self.assertEqual(json.loads(file.read_text()), dict(self.new, db="db@old"))
            self.assertEqual(json.loads(self.file.read_text()), self.old)

    def test_stop_during_pull_prevents_restart(self):
        self.running.side_effect = [self.old, {}]
        with self.assertRaisesRegex(RuntimeError, "Running services changed"):
            deploy.update("dev", "dev-6-1", self.new, True)
        self.assertEqual(self.compose.call_count, 3)
        self.assertEqual(json.loads(self.file.read_text()), self.old)
