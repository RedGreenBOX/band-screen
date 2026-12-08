import unittest
from tools.mi_fitness_probe import classify_cache, version_from_dump

class ProbeTests(unittest.TestCase):
    def test_counts_only(self):
        report = classify_cache("/sdcard/Android/data/com.mi.health/files/WatchFace/private-id/resource.bin\n/sdcard/Android/data/com.mi.health/files/WatchFace/private-id/example.ZIP\npermission denied\n")
        self.assertEqual(report, {"bin": 1, "zip": 1, "json": 0, "other": 0})
        self.assertNotIn("private-id", repr(report))
    def test_version(self):
        self.assertEqual(version_from_dump("  versionName=3.45.0i\n"), "3.45.0i")
        self.assertIsNone(version_from_dump("missing"))
