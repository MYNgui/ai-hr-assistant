import tempfile
import unittest
from pathlib import Path

import init_environment as setup


class EnvironmentTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.images = {s: f"example/{s}@sha256:" + "a" * 64 for s in ("frontend", "backend", "db")}

    def test_separate_credentials_and_networks(self):
        secrets = set()
        for stage in ("dev", "sit", "stg"):
            setup.initialize(self.root, stage, "services: {}", self.images)
            path = self.root / stage
            values = dict(line.split("=", 1) for line in (path / ".env").read_text().splitlines())
            self.assertEqual(values["COMPOSE_PROJECT_NAME"], f"aihr-{stage}")
            secrets.update((values["JWT_SECRET"], values["POSTGRES_PASSWORD"]))
            override = (path / "compose.override.yaml").read_text()
            self.assertEqual(override.count("ports: !reset []"), 3)
            self.assertIn(f"aihr-prod-proxy_{stage}", override)
            self.assertIn(f"aliases: [{stage}-web]", override)
        self.assertEqual(len(secrets), 6)

    def test_refuse_prod_and_nonempty_directory(self):
        with self.assertRaises(ValueError):
            setup.initialize(self.root, "prod", "", self.images)
        self.assertFalse((self.root / "prod").exists())
        setup.initialize(self.root, "dev", "", self.images)
        before = (self.root / "dev/.env").read_bytes()
        with self.assertRaises(ValueError):
            setup.initialize(self.root, "dev", "", self.images)
        self.assertEqual((self.root / "dev/.env").read_bytes(), before)
