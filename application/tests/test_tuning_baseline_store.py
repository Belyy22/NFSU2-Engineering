from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1] / "service"
sys.path.insert(0, str(SERVICE_DIR))

_TEST_DATA_DIR = tempfile.TemporaryDirectory()
_PREVIOUS_LOCALAPPDATA = os.environ.get("LOCALAPPDATA")
os.environ["LOCALAPPDATA"] = _TEST_DATA_DIR.name
import server
if _PREVIOUS_LOCALAPPDATA is None:
    os.environ.pop("LOCALAPPDATA", None)
else:
    os.environ["LOCALAPPDATA"] = _PREVIOUS_LOCALAPPDATA


class TuningBaselineLookupTests(unittest.TestCase):
    def setUp(self):
        self.store = server.Store.__new__(server.Store)
        self.store.db = sqlite3.connect(":memory:")
        self.store.db.row_factory = sqlite3.Row
        self.store.db.execute("""
            CREATE TABLE tuning_baselines(
                id INTEGER PRIMARY KEY, vehicle_key TEXT, build_hash TEXT, profile TEXT,
                sliders_json TEXT, stance_json TEXT, source_config_id INTEGER, captured_at REAL
            )
        """)

    def tearDown(self):
        self.store.db.close()

    def add_baseline(self, build_hash, profile="street", captured_at=1, sliders='{"frontSprings":0.1}'):
        self.store.db.execute("""
            INSERT INTO tuning_baselines(vehicle_key,build_hash,profile,sliders_json,stance_json,source_config_id,captured_at)
            VALUES('mustang',?,?,?,'{}',1,?)
        """, (build_hash, profile, sliders, captured_at))
        self.store.db.commit()

    def test_previous_package_default_remains_visible_but_incompatible(self):
        self.add_baseline("old-package", captured_at=10)
        baseline = self.store.get_tuning_baseline("mustang", "new-package", "street")
        self.assertIsNotNone(baseline)
        self.assertFalse(baseline["build_compatible"])
        self.assertEqual(baseline["sliders"], {"frontSprings": 0.1})

    def test_exact_package_default_takes_precedence(self):
        self.add_baseline("old-package", captured_at=20, sliders='{"frontSprings":0.1}')
        self.add_baseline("new-package", captured_at=10, sliders='{"frontSprings":0.7}')
        baseline = self.store.get_tuning_baseline("mustang", "new-package", "street")
        self.assertTrue(baseline["build_compatible"])
        self.assertEqual(baseline["sliders"], {"frontSprings": 0.7})

    def test_other_dynoprofile_default_remains_visible_but_incompatible(self):
        self.add_baseline("old-package", profile="drift", captured_at=10)
        baseline = self.store.get_tuning_baseline("mustang", "new-package", "street")
        self.assertIsNotNone(baseline)
        self.assertFalse(baseline["profile_compatible"])

    def test_matching_profile_precedes_newer_other_profile(self):
        self.add_baseline("old-package", profile="street", captured_at=5)
        self.add_baseline("new-package", profile="drift", captured_at=20)
        baseline = self.store.get_tuning_baseline("mustang", "newer-package", "street")
        self.assertEqual(baseline["profile"], "street")
        self.assertFalse(baseline["build_compatible"])
        self.assertTrue(baseline["profile_compatible"])


if __name__ == "__main__":
    unittest.main()
