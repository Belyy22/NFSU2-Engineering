import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

# Import the service with an isolated temporary data directory; never touch a
# developer's or user's normal Engineering database during this test.
_test_data = tempfile.TemporaryDirectory(prefix="nfsu2-map-test-")
os.environ["LOCALAPPDATA"] = _test_data.name
_service = Path(__file__).resolve().parents[1] / "service"
sys.path.insert(0, str(_service))
import server


class SpatialMapGroupingTests(unittest.TestCase):
    def setUp(self):
        self.store = object.__new__(server.Store)
        self.store.db = sqlite3.connect(":memory:")
        self.store.db.row_factory = sqlite3.Row
        self.store.db.executescript("""
            CREATE TABLE episodes(
                id INTEGER PRIMARY KEY, map TEXT, track INTEGER, area TEXT,
                race_kind TEXT, session_id INTEGER, started_at REAL
            );
            CREATE TABLE routes(
                id INTEGER PRIMARY KEY, track_id TEXT, track_name TEXT,
                reverse INTEGER, closed INTEGER, length_m REAL,
                sector_fracs_json TEXT, points_json TEXT,
                first_seen REAL, last_seen REAL
            );
            CREATE TABLE samples(
                id INTEGER PRIMARY KEY, map TEXT, track INTEGER,
                spatial_json TEXT
            );
        """)
        self.store.db.executemany(
            "INSERT INTO episodes(id,map,track,area,race_kind,session_id,started_at) VALUES(?,?,?,?,?,?,?)",
            [
                (1, "bayview", 4000, "City Core", "circuit", 10, 100.0),
                (2, "bayview", 4000, "Bayview", "circuit", 10, 101.0),
                (3, "bayview", 4000, "Airport", "drift", 11, 102.0),
            ],
        )
        self.store.db.executemany(
            "INSERT INTO samples(id,map,track,spatial_json) VALUES(?,?,?,?)",
            [
                (1, "bayview", 4000, '{"u2ml":{"position_m":[1,2,3]}}'),
                (2, "bayview", 4000, '{"u2ml":{"position_m":[2,3,4]}}'),
            ],
        )

    def tearDown(self):
        self.store.db.close()

    def test_areas_are_subdivisions_not_duplicate_map_cards(self):
        maps = self.store.list_maps()
        self.assertEqual(len(maps), 1)
        self.assertEqual(maps[0]["map"], "bayview")
        self.assertEqual(maps[0]["track"], "4000")
        self.assertEqual(maps[0]["episodes"], 3)
        self.assertEqual(maps[0]["sessions"], 2)
        self.assertEqual(maps[0]["area_list"], ["Airport", "Bayview", "City Core"])
        self.assertEqual(maps[0]["spatial_samples"], 2)


if __name__ == "__main__":
    unittest.main()
