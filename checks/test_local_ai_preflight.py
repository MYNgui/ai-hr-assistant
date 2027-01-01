import io
import unittest
from unittest.mock import patch

import local_ai_preflight as ai


class Driver:
    def cuInit(self, flags):
        return 0

    def cuDriverGetVersion(self, version):
        version._obj.value = 12080
        return 0

    def cuDeviceGetCount(self, count):
        count._obj.value = 1
        return 0

    def cuDeviceGet(self, device, index):
        device._obj.value = index
        return 0

    def cuDeviceGetName(self, name, length, device):
        name.value = b"Test GPU"
        return 0

    def cuDeviceTotalMem_v2(self, total, device):
        total._obj.value = 8 * 2**30
        return 0

    def cuDeviceComputeCapability(self, major, minor, device):
        major._obj.value, minor._obj.value = 8, 6
        return 0


class PreflightTest(unittest.TestCase):
    def setUp(self):
        self.log = self.enterContext(patch("sys.stdout", new_callable=io.StringIO))

    def test_driver_query(self):
        with patch.object(ai.ctypes, "CDLL", return_value=Driver()):
            self.assertTrue(ai.probe())
        self.assertIn("12.8", self.log.getvalue())
        self.assertIn("8192 MiB, compute capability 8.6", self.log.getvalue())

    def test_missing_library(self):
        with patch.object(ai.ctypes, "CDLL", side_effect=OSError("missing")):
            self.assertFalse(ai.probe())

    def test_docker_uses_existing_image_only(self):
        with patch.object(ai, "command", side_effect=["sha256:test", "CUDA DETECTED"]) as run:
            self.assertTrue(ai.docker_probe())
        args = run.call_args.args
        self.assertIn("--rm", args)
        self.assertIn("--read-only", args)
        self.assertEqual(args[args.index("--network") + 1], "none")
        self.assertEqual(args[args.index("--pull") + 1], "never")
        self.assertIn("sha256:test", args)
        self.assertNotIn("-v", args)

    def test_no_local_image(self):
        with patch.object(ai, "command", return_value="Exit 1: not found") as run:
            self.assertFalse(ai.docker_probe())
        self.assertTrue(all("run" not in c.args for c in run.call_args_list))
