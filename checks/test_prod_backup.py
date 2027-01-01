from datetime import datetime, timezone
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import prod_backup as backup


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(backup, "ROOT", self.root))
        self.enterContext(patch.object(backup, "dump", side_effect=lambda path: path.write_bytes(b"data")))
        self.real_restore = backup.restore_test
        self.restore = self.enterContext(patch.object(backup, "restore_test"))

    def test_retention_preserves_manual_files(self):
        manual = self.root / "prod_20270101_010101.dump"
        manual.write_bytes(b"original")
        with patch.object(backup, "KEEP", 1), patch.object(backup, "datetime") as clock:
            clock.now.side_effect = [datetime(2027, 1, day, tzinfo=timezone.utc) for day in (1, 2)]
            backup.backup()
            first, = backup.archives()
            backup.backup()
            self.assertFalse(first.exists())
            self.assertEqual(len(backup.archives()), 1)
            self.assertEqual(manual.read_bytes(), b"original")

    def test_verify_damaged_backup(self):
        backup.backup()
        saved, = backup.archives()
        (saved / backup.ARCHIVE).write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "checksum"):
            backup.verify(saved)
        self.restore.assert_called_once()

    def test_failed_restore_does_not_publish_or_rotate(self):
        backup.backup()
        saved = backup.archives()
        self.restore.side_effect = RuntimeError("restore failure")
        with patch.object(backup, "rotate") as rotate, self.assertRaises(RuntimeError):
            backup.backup()
        rotate.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), saved)

    def test_failed_restore_removes_only_temporary_container(self):
        path = self.root / backup.ARCHIVE
        path.write_bytes(b"test")
        with patch.object(backup, "output", side_effect=["sha256:test", "temporary"]) as output, \
                patch("subprocess.run") as ready, patch.object(backup, "docker") as docker:
            ready.return_value.returncode = 0
            docker.side_effect = [RuntimeError("invalid dump"), None]
            with self.assertRaises(RuntimeError):
                self.real_restore(path)
            args = output.call_args.args
            self.assertEqual(args[args.index("--network") + 1], "none")
            self.assertNotIn("-v", args)
            self.assertEqual(docker.call_args_list[0].args[2], "temporary")
            self.assertEqual(docker.call_args.args, ("rm", "-f", "-v", "temporary"))
