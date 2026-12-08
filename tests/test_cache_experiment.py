import unittest
from tools.mi_fitness_cache_experiment import validate_target, validate_original, validate_candidate, digest

class CacheTests(unittest.TestCase):
    def test_allowed(self):
        path = "/sdcard/Android/data/com.xiaomi.wearable/files/WatchFace/123/resource.bin"
        self.assertEqual(validate_target(path), path)
    def test_denied(self):
        for path in ("/data/data/com.mi.health/files/WatchFace/resource.bin",
                     "/sdcard/Android/data/com.mi.health/files/WatchFace/../resource.bin",
                     "/sdcard/Android/data/com.mi.health/files/WatchFace/a.bin;id",
                     "/sdcard/Android/data/other/files/WatchFace/a.bin"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    validate_target(path)
    def test_magic(self):
        good = bytes.fromhex("5aa53412") + bytes(252)
        self.assertEqual(validate_original(good), good)
        with self.assertRaises(ValueError):
            validate_original(bytes(256))
        with self.assertRaises(ValueError):
            validate_candidate(good)
