import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

# Import the service with an isolated temporary data directory; never touch a
# developer's or user's normal Engineering database during this test.
_test_data = tempfile.mkdtemp(prefix="nfsu2-map-test-")
# The imported service keeps its SQLite connection open for the test process;
# the CI runner is ephemeral, so do not remove this directory at interpreter exit.
os.environ["LOCALAPPDATA"] = _test_data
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
                id INTEGER PRIMARY KEY, map TEXT, track INTEGER, activity TEXT,
                spatial_json TEXT, wheel_surface_json TEXT NOT NULL DEFAULT '[]',
                wheel_ground_json TEXT NOT NULL DEFAULT '[]', airborne INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE drive_runs(
                id INTEGER PRIMARY KEY, session_id INTEGER, map TEXT, track INTEGER,
                area TEXT, started_at REAL
            );
            CREATE TABLE drive_samples(
                run_id INTEGER, sample_id INTEGER, recorded_at REAL, impact INTEGER NOT NULL DEFAULT 0,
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

    def test_free_roam_run_creates_map_and_persists_observed_xy_trace(self):
        self.store.db.execute("INSERT INTO drive_runs(id,session_id,map,track,area,started_at) VALUES(1,20,'free-roam-test',4000,'City Core',200.0)")
        self.store.db.executemany("INSERT INTO drive_samples(run_id,sample_id,recorded_at,spatial_json) VALUES(1,?,?,?)", [(101,200.0,'{"u2ml":{"position_m":[10,20,3]}}'),(102,201.0,'{"u2ml":{"position_m":[15,25,3]}}'),(103,202.0,'{"u2ml":{"position_m":[20,30,4]}}')])
        maps=self.store.list_maps()
        free_roam=next(m for m in maps if m['map']=='free-roam-test')
        self.assertEqual(free_roam['track'],'4000')
        self.assertEqual(free_roam['episodes'],0)
        self.assertEqual(free_roam['observed_trace_samples'],3)
        self.assertEqual(free_roam['route_points'],[[10.0,20.0],[15.0,25.0],[20.0,30.0]])
        self.assertIn('posiciones mundiales',free_roam['trace_source'])

    def test_free_roam_map_without_track_can_be_saved(self):
        self.store.db.execute("INSERT INTO drive_runs(id,session_id,map,track,area,started_at) VALUES(2,21,'airport',NULL,'Airport',300.0)")
        self.store.db.executemany("INSERT INTO drive_samples(run_id,sample_id,recorded_at,spatial_json) VALUES(2,?,?,?)", [(201,300.0,'{"u2ml":{"position_m":[1,2,0]}}'),(202,301.0,'{"u2ml":{"position_m":[2,3,0]}}')])
        maps=self.store.list_maps()
        airport=next(m for m in maps if m['map']=='airport')
        self.assertEqual(airport['track'],'—')
        self.assertEqual(airport['route_points'],[[1.0,2.0],[2.0,3.0]])
        self.assertEqual(airport['episodes'],0)

    def test_map_accumulates_per_wheel_surface_cells_and_prioritizes_road(self):
        self.store.db.execute("INSERT INTO drive_runs(id,session_id,map,track,area,started_at) VALUES(3,30,'surface-test',4000,'City Core',400.0)")
        records=[
            (301,'["road","grass","grass","dirt"]','[true,false,true,false]','{"u2ml":{"position_m":[4.1,6.2,1.0]}}',0),
            (302,'["grass","road","grass","dirt"]','[true,true,true,true]','{"u2ml":{"position_m":[4.4,6.1,1.1]}}',0),
            (303,'["sand","sand","sand","sand"]','[true,true,true,true]','{"u2ml":{"position_m":[12.2,8.1,0.2]}}',0),
            # An airborne sample must not paint terrain, even if wheel contact is stale.
            (304,'["road","road","road","road"]','[true,true,true,true]','{"u2ml":{"position_m":[20.2,20.2,8.0]}}',1),
            (305,'["dirt","dirt","dirt","dirt"]','[false,false,false,false]','{"u2ml":{"position_m":[30.2,30.2,0.0]}}',0),
        ]
        for sid,surfaces,ground,spatial,airborne in records:
            self.store.db.execute("INSERT INTO samples(id,map,track,spatial_json,wheel_surface_json,wheel_ground_json,airborne) VALUES(?,?,?,?,?,?,?)",(sid,'surface-test',4000,spatial,surfaces,ground,airborne))
            self.store.db.execute("INSERT INTO drive_samples(run_id,sample_id,recorded_at,spatial_json) VALUES(3,?,?,?)",(sid,400.0+sid-301,spatial))
        # Legacy rows did not persist the explicit airborne flag, but their
        # activity classification still prevents airborne/contact samples painting terrain.
        legacy_spatial='{"u2ml":{"position_m":[40.2,40.2,9.0]}}'
        self.store.db.execute("INSERT INTO samples(id,map,track,activity,spatial_json,wheel_surface_json,wheel_ground_json,airborne) VALUES(306,'surface-test',4000,'airborne/contact',?,'[\"road\",\"road\",\"road\",\"road\"]','[true,true,true,true]',0)",(legacy_spatial,))
        self.store.db.execute("INSERT INTO drive_samples(run_id,sample_id,recorded_at,spatial_json) VALUES(3,306,405.0,?)",(legacy_spatial,))
        result=next(m for m in self.store.list_maps() if m['map']=='surface-test')
        self.assertEqual(result['terrain_cell_count'],2)
        road_cell=next(c for c in result['terrain_cells'] if c['surface']=='road')
        self.assertEqual(road_cell['surface_counts'],{'road':2,'grass':3,'dirt':1})
        self.assertEqual(road_cell['surface_detail'],'road')
        self.assertGreater(road_cell['elevation_alpha'],0.28)
        self.assertEqual(result['terrain_surface_legend']['road'],2)
        self.assertEqual(result['terrain_surface_legend']['sand'],4)
        self.assertFalse(any(c['x']==21.0 and c['y']==21.0 for c in result['terrain_cells']))
        self.assertFalse(any(c['x']==31.0 and c['y']==31.0 for c in result['terrain_cells']))
        self.assertFalse(any(c['x']==41.0 and c['y']==41.0 for c in result['terrain_cells']))

    def test_areas_are_subdivisions_not_duplicate_map_cards(self):
        maps = self.store.list_maps()
        self.assertEqual(len(maps), 1)
        self.assertEqual(maps[0]["map"], "bayview")
        self.assertEqual(maps[0]["track"], "4000")
        self.assertEqual(maps[0]["episodes"], 3)
        self.assertEqual(maps[0]["sessions"], 2)
        self.assertEqual(maps[0]["area_list"], ["Airport", "Bayview", "City Core"])
        self.assertEqual(maps[0]["spatial_samples"], 2)

    def test_map_cache_is_reused_and_invalidated_by_new_episode(self):
        first=self.store.list_maps()
        cached_before=self.store.db.execute(
            "SELECT signature,data_json,updated_at FROM maps_cache WHERE id=1"
        ).fetchone()
        second=self.store.list_maps()
        cached_after=self.store.db.execute(
            "SELECT signature,data_json,updated_at FROM maps_cache WHERE id=1"
        ).fetchone()
        self.assertEqual(first,second)
        self.assertEqual(tuple(cached_before),tuple(cached_after))

        self.store.db.execute(
            "INSERT INTO episodes(id,map,track,area,race_kind,session_id,started_at) VALUES(4,'bayview',4000,'Harbor','circuit',12,103.0)"
        )
        refreshed=self.store.list_maps()
        self.assertEqual(refreshed[0]["episodes"],4)
        self.assertIn("Harbor",refreshed[0]["area_list"])


if __name__ == "__main__":
    unittest.main()
