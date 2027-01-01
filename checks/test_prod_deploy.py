import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

import prod_deploy as prod


class ProdDeploymentTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.config = (Path(__file__).resolve().parents[1] / "deploy/proxy/config/Caddyfile").read_text()
        self.enterContext(patch.object(prod, "CADDY", root / "Caddyfile"))
        prod.CADDY.write_text(self.config)
        self.healthy = self.enterContext(patch.object(prod, "healthy"))
        self.reload = self.enterContext(patch.object(prod, "reload_config"))
        self.probe = self.enterContext(patch.object(prod, "probe"))

    def test_switch_only_changes_prod(self):
        for slot in ("green", "blue", "legacy"):
            prod.switch(prod.CADDY.read_text(), slot)
            config = self.reload.call_args.args[0]
            self.assertEqual(prod.active(config), slot)
            self.assertEqual(config.split("# Forward")[1], self.config.split("# Forward")[1])
            prod.CADDY.write_text(config)
        self.assertEqual(prod.CADDY.read_text(), self.config)

    def test_unhealthy_target(self):
        self.healthy.side_effect = RuntimeError("unhealthy")
        with self.assertRaises(RuntimeError):
            prod.switch(self.config, "green")
        self.reload.assert_not_called()

    def test_failed_probe_restores_previous_route(self):
        self.probe.side_effect = [RuntimeError("bad response"), None]
        with self.assertRaisesRegex(RuntimeError, "bad response"):
            prod.switch(self.config, "green")
        self.reload.assert_called_with(self.config)
        self.assertEqual(self.probe.call_args_list, [call("green"), call("legacy")])

    def test_changed_config_blocks_switch(self):
        prod.CADDY.write_text("# edit\n" + self.config)
        with self.assertRaises(ValueError):
            prod.active("unknown")
        with self.assertRaises(RuntimeError):
            prod.switch(self.config, "green")
        self.reload.assert_not_called()

    def test_tag_must_match(self):
        with patch.object(prod.deploy_agent, "latest", return_value=iter([("prod", {"tag_name": "prod-2-1"})])):
            with self.assertRaises(ValueError):
                prod.prepare("legacy", "prod-1-1")
        self.probe.assert_not_called()

    def test_new_slot_tracks_only_application_images(self):
        images = {"frontend": "ui", "backend": "api", "db": "pinned"}
        for slot in ("blue", "green"):
            recorded = prod.slot_images(slot, images)
            self.assertEqual(recorded, {f"aihr-prod-{slot}-frontend-1": "ui",
                                        f"aihr-prod-{slot}-backend-1": "api"})
            self.assertEqual(prod.slot_names(slot, recorded), list(recorded))

    def test_previous_slot_names_still_support_rollback(self):
        old = {"aihr-prod-green-web-1": "ui", "aihr-prod-green-api-1": "api"}
        self.assertEqual(prod.slot_names("green", old), list(old))

    def test_reject_mixed_or_foreign_slot_names(self):
        for names in (["aihr-prod-green-web-1", "aihr-prod-green-backend-1"],
                      ["aihr-prod-blue-frontend-1", "aihr-prod-blue-backend-1"], []):
            with self.assertRaises(ValueError):
                prod.slot_names("green", dict.fromkeys(names))
