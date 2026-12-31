import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import dev_update as dev


class DevUpdateTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(dev, "DEV", self.root))
        self.enterContext(patch("sys.stdout", new_callable=io.StringIO))
        self.old = {s: f"{s}@old" for s in ("frontend", "backend", "db")}
        self.new = {s: f"{s}@new" for s in self.old}
        self.file = self.root / "compose.override.yaml"
        self.file.write_text(json.dumps(self.old))
        self.running = self.enterContext(patch("deploy_agent.running_images", return_value=self.old))
        self.compose = self.enterContext(patch.object(dev, "compose"))
        self.route = self.enterContext(patch.object(dev, "check_route"))

    def test_preview_and_db_only_do_not_deploy(self):
        dev.update("dev-1-1", self.new, False)
        dev.update("dev-1-1", dict(self.old, db="db@new"), True)
        self.compose.assert_not_called()
        self.assertEqual(json.loads(self.file.read_text()), self.old)

    def test_app_update_keeps_database(self):
        dev.update("dev-2-1", self.new, True)
        self.running.assert_called_once_with("dev")
        self.assertEqual(json.loads(self.file.read_text()), dict(self.new, db="db@old"))
        self.assertEqual(json.loads((self.root / ".previous.yaml").read_text()), self.old)
        up = self.compose.call_args.args
        self.assertIn("--no-deps", up)
        self.assertEqual(up[-2:], dev.APPS)
        self.assertEqual(self.route.call_count, 2)

    def test_migration_failure_stops_before_up(self):
        self.compose.side_effect = [None, None, subprocess.CalledProcessError(1, "alembic")]
        with self.assertRaises(subprocess.CalledProcessError):
            dev.update("dev-3-1", self.new, True)
        self.assertIn("--check-heads", self.compose.call_args.args)
        self.assertEqual(json.loads(self.file.read_text()), self.old)

    def test_bad_route_rolls_back_and_blocks_repeat(self):
        self.route.side_effect = [None, RuntimeError("bad route"), None]
        with self.assertRaisesRegex(RuntimeError, "bad route"):
            dev.update("dev-4-1", self.new, True)
        self.assertEqual(self.compose.call_args.args[:2], (self.file, "up"))
        self.assertEqual(json.loads(self.file.read_text()), self.old)
        with self.assertRaisesRegex(RuntimeError, "previously failed"):
            dev.update("dev-4-1", self.new, True)

    def test_stopped_stack_preserved(self):
        self.running.return_value = {}
        with self.assertRaises(RuntimeError):
            dev.update("dev-5-1", self.new, True)
        self.compose.assert_not_called()
