from __future__ import annotations

import importlib.util
import json
import logging
import os
import sys
import tempfile
import time
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

APP_ROOT = Path(__file__).resolve().parents[1]
SERVICE_DIR = APP_ROOT / "service"
_original_localappdata = os.environ.get("LOCALAPPDATA")
_test_data = tempfile.TemporaryDirectory(prefix="nfsu2-api-guard-")
os.environ["LOCALAPPDATA"] = _test_data.name
sys.path.insert(0, str(SERVICE_DIR))
_spec = importlib.util.spec_from_file_location(
    "nfsu2_security_test_server", SERVICE_DIR / "server.py"
)
server = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(server)

# The other test module configures logging against its own temporary directory.
# Silence HTTP access logs here so its teardown cannot affect this test server.
server.Handler.log_message = lambda self, fmt, *args: None


class LocalApiSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not str(server.DB_PATH).startswith(_test_data.name):
            raise AssertionError("Security tests must use temporary app data")
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.httpd.server_port}"
        cls.local_origin = cls.base_url

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.thread.join(timeout=3)
        cls.httpd.server_close()
        server.STORE.db.close()

    def request(self, path: str, *, method: str = "GET",
                origin: str | None = None,
                extra_headers: dict[str, str] | None = None):
        headers = dict(extra_headers or {})
        if origin is not None:
            headers["Origin"] = origin
        request = Request(self.base_url + path, headers=headers, method=method)
        try:
            with urlopen(request, timeout=3) as response:
                payload = response.read()
                return response.status, json.loads(payload) if payload else {}
        except HTTPError as error:
            with error:
                payload = error.read()
                return error.code, json.loads(payload) if payload else {}

    def test_sensitive_api_gets_reject_cross_site_and_missing_metadata(self):
        endpoints = (
            "/api/summary", "/api/sessions", "/api/configs", "/api/episodes",
            "/api/current", "/api/maps", "/api/runs", "/api/run?id=1",
            "/api/learning", "/api/interactions", "/api/changes",
        )
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint, case="cross-site"):
                self.assertEqual(
                    self.request(endpoint, origin="https://attacker.example")[0], 403
                )
            with self.subTest(endpoint=endpoint, case="no-origin-metadata"):
                self.assertEqual(self.request(endpoint)[0], 403)

    def test_dashboard_same_origin_fetch_without_origin_is_allowed(self):
        status, _ = self.request(
            "/api/summary",
            extra_headers={
                "Sec-Fetch-Site": "same-origin",
                "Referer": self.local_origin + "/",
            },
        )
        self.assertEqual(status, 200)

    def test_host_header_blocks_dns_rebinding(self):
        status, _ = self.request(
            "/api/summary", origin=self.local_origin,
            extra_headers={"Host": "attacker.example"},
        )
        self.assertEqual(status, 403)

    def test_health_is_limited_to_dashboard_or_extension(self):
        self.assertEqual(
            self.request("/api/health", origin="https://attacker.example")[0], 403
        )
        self.assertEqual(self.request("/api/health", origin=self.local_origin)[0], 200)
        self.assertEqual(
            self.request("/api/health", origin=server.EXTENSION_ORIGIN)[0], 200
        )

    def test_extension_health_preflight_allows_private_network_get(self):
        status, _ = self.request(
            "/api/health", method="OPTIONS",
            origin=server.EXTENSION_ORIGIN,
            extra_headers={
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Private-Network": "true",
            },
        )
        self.assertEqual(status, 204)

    def test_health_preflight_rejects_untrusted_origins(self):
        status, _ = self.request(
            "/api/health", method="OPTIONS",
            origin="https://attacker.example",
            extra_headers={"Access-Control-Request-Method": "GET"},
        )
        self.assertEqual(status, 403)

    def test_backup_is_post_only_and_local_dashboard_only(self):
        with patch.object(server.STORE, "backup_now", return_value="temporary-backup"):
            self.assertEqual(self.request("/api/backup", origin=self.local_origin)[0], 404)
            self.assertEqual(
                self.request("/api/backup", method="POST",
                             origin="https://attacker.example")[0], 403
            )
            status, payload = self.request(
                "/api/backup", method="POST", origin=self.local_origin
            )
            self.assertEqual(status, 200)
            self.assertEqual(payload["path"], "temporary-backup")


    def create_test_config(self):
        now = 1_800_000_000.0
        key = f"baseline-test-{time.time_ns()}"
        with server.STORE.db:
            vehicle = server.STORE.db.execute(
                "INSERT INTO vehicles(vehicle_key,model,first_seen,last_seen) VALUES(?,?,?,?)",
                (key, "Baseline Test Car", now, now),
            )
            config = server.STORE.db.execute(
                """INSERT INTO configs(config_hash,vehicle_id,profile,sliders_json,dyno_custom,
                   build_hash,stance_json,created_at,first_seen,last_seen)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (key + "-hash", vehicle.lastrowid, "circuit",
                 json.dumps({"frontSprings": 0.0, "rearSprings": 0.0}),
                 0, "test-build", "{}", now, now, now),
            )
        return config.lastrowid, key

    def test_json_ignores_expected_client_disconnects(self):
        handler = object.__new__(server.Handler)
        handler.headers = {}
        handler.send_response = lambda _code: None
        handler.send_header = lambda *_args: None
        handler.end_headers = lambda: None

        class BrokenWriter:
            def write(self, _payload):
                raise ConnectionAbortedError(10053, "client closed connection")

        handler.wfile = BrokenWriter()
        # A closed browser connection must not bubble up as a request traceback.
        handler._json(200, {"ok": True})

    def test_json_still_raises_unrelated_socket_errors(self):
        handler = object.__new__(server.Handler)
        handler.headers = {}
        handler.send_response = lambda _code: None
        handler.send_header = lambda *_args: None
        handler.end_headers = lambda: None

        class BrokenWriter:
            def write(self, _payload):
                raise OSError(5, "unrelated I/O error")

        handler.wfile = BrokenWriter()
        with self.assertRaises(OSError):
            handler._json(200, {"ok": True})

    def test_tuning_baseline_is_saved_once_per_vehicle_build_and_profile(self):
        config_id, key = self.create_test_config()
        baseline = server.STORE.save_tuning_baseline(config_id)
        self.assertEqual(baseline["vehicle_key"], key)
        self.assertEqual(baseline["build_hash"], "test-build")
        self.assertEqual(baseline["profile"], "circuit")
        self.assertEqual(baseline["sliders"]["frontSprings"], 0.0)
        with self.assertRaisesRegex(ValueError, "Ya existe un Default"):
            server.STORE.save_tuning_baseline(config_id)
        loaded = server.STORE.get_tuning_baseline(key, "test-build", "circuit")
        self.assertEqual(loaded["id"], baseline["id"])

    def test_tuning_baseline_replacement_archives_previous_default(self):
        config_id, key = self.create_test_config()
        original = server.STORE.save_tuning_baseline(config_id)
        vehicle_id = server.STORE.db.execute(
            "SELECT vehicle_id FROM configs WHERE id=?", (config_id,)
        ).fetchone()["vehicle_id"]
        with server.STORE.db:
            replacement_id = server.STORE.db.execute(
                """INSERT INTO configs(config_hash,vehicle_id,profile,sliders_json,dyno_custom,
                   build_hash,stance_json,created_at,first_seen,last_seen)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (key + "-replacement-hash", vehicle_id, "circuit",
                 json.dumps({"frontSprings": 0.25, "rearSprings": -0.25}),
                 0, "test-build", "{}", 1_800_000_001.0, 1_800_000_001.0, 1_800_000_001.0),
            ).lastrowid
        replacement = server.STORE.save_tuning_baseline(replacement_id, replace_existing=True)
        self.assertEqual(replacement["id"], original["id"])
        self.assertEqual(replacement["source_config_id"], replacement_id)
        archived = server.STORE.db.execute(
            "SELECT * FROM tuning_baseline_history WHERE vehicle_key=?", (key,)
        ).fetchall()
        self.assertEqual(len(archived), 1)
        self.assertEqual(archived[0]["source_config_id"], config_id)

    def test_tuning_baseline_rejects_unknown_config(self):
        with self.assertRaisesRegex(ValueError, "no existe"):
            server.STORE.save_tuning_baseline(-1)

    def test_tuning_baseline_endpoint_requires_local_dashboard_and_explicit_confirmation(self):
        config_id, vehicle_key = self.create_test_config()
        body = json.dumps({
            "config_id": config_id,
            "confirm": "I_CONFIRM_FACTORY_DEFAULT",
        }).encode("utf-8")
        status, _payload = self.request(
            "/api/tuning-baseline", method="POST",
            origin="https://attacker.example",
            extra_headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 403)
        request = Request(
            self.base_url + "/api/tuning-baseline",
            data=json.dumps({"config_id": config_id}).encode("utf-8"),
            headers={"Origin": self.local_origin, "Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 400)
        request = Request(
            self.base_url + "/api/tuning-baseline", data=body,
            headers={"Origin": self.local_origin, "Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=3) as response:
            payload = json.loads(response.read())
        self.assertEqual(response.status, 200)
        self.assertEqual(payload["baseline"]["vehicle_key"], vehicle_key)


    def test_car_info_updates_are_persisted_without_world_samples_for_dyno(self):
        car_key = f"dyno-live-{time.time_ns()}"
        info = {
            "carKey": car_key, "carModel": "240SX", "name": "240SX",
            "drivetrain": "RWD", "mass": 1200, "power": 250,
            "dyno": {"setup": "circuit", "custom": True,
                     "sliders": {"finalDrive": 0.15, "gears": [0.1, 0.2, 0.3]}},
        }
        self.assertEqual(server.STORE.ingest({"carInfo": info, "samples": []}), 0)
        current = server.STORE.current_vehicle()
        self.assertTrue(current["detected"])
        self.assertEqual(current["source"], "car-info")
        self.assertEqual(current["vehicle_key"], car_key)
        self.assertAlmostEqual(current["sliders"]["finalDrive"], 0.15)
        self.assertEqual(
            server.STORE.db.execute("SELECT COUNT(*) FROM samples").fetchone()[0], 0
        )
        self.assertEqual(
            server.STORE.db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 0
        )

        changed = {**info, "dyno": {**info["dyno"], "sliders": {
            "finalDrive": 0.35, "gears": [0.2, 0.3, 0.4]
        }}}
        self.assertEqual(server.STORE.ingest({"carInfo": changed, "samples": []}), 0)
        current = server.STORE.current_vehicle()
        self.assertEqual(current["source"], "car-info")
        self.assertAlmostEqual(current["sliders"]["finalDrive"], 0.35)
        self.assertEqual(current["car_info"]["dyno"]["sliders"]["gears"], [0.2, 0.3, 0.4])

    def test_ingest_persists_modloader_spatial_data_on_samples_and_drive_samples(self):
        now = time.time()
        car_key = f"spatial-test-{time.time_ns()}"
        car_info = {
            "carKey": car_key, "carModel": "240SX", "name": "240SX",
            "drivetrain": "RWD", "mass": 1200, "power": 250,
            "dyno": {"setup": "drift", "sliders": {}, "custom": False},
        }
        snapshot = {
            "u2ml": {
                "timestamp_ms": int(now * 1000), "position_m": [123.5, -42.0, 8.25],
                "velocity_mps": [25.0, 3.0, 0.0],
                "orientation_rows": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
                "forward": [0, 1, 0], "coordinate_system": "world-metres-z-up",
                "age_ms": 12,
            }
        }
        sample = {
            "car": 1, "carKey": car_key, "carModel": "240SX",
            "_receivedAt": now, "_carInfo": car_info, "_spatial": snapshot,
            "_spatialKeys": ["u2ml.position_m", "u2ml.velocity_mps"],
            "state": {"world": True}, "speed": 25.2, "time": 12.5, "frame": 100,
            "throttle": 0.6, "brake": 0.0, "handbrake": 0.0, "clutch": 0.0,
            "steer": 0.2, "steerAngle": 0.1, "slipAngle": 0.2,
            "angVel": [0.0, 0.0, 0.1], "accel": [0.0, 1.0, 0.0],
            "wheels": {
                "ground": [True, True, True, True], "surface": ["asphalt"] * 4,
                "slipLat": [0.0] * 4, "slipLong": [0.0] * 4,
                "grip": [1.0] * 4, "susp": [0.1] * 4,
            },
            "race": {"kind": "drift"}, "map": "Palmont", "area": "Jackson Heights",
            "input": {"device": "keyboard"}, "drift": {"handling": "drift"},
        }
        stored = server.STORE.ingest({"carInfo": car_info, "samples": [sample]})
        self.assertEqual(stored, 1)
        row = server.STORE.db.execute(
            """SELECT s.spatial_json,c.profile,s.map,s.area FROM samples s
               JOIN configs c ON c.id=s.config_id WHERE c.vehicle_id=(
                 SELECT id FROM vehicles WHERE vehicle_key=?) ORDER BY s.id DESC LIMIT 1""",
            (car_key,),
        ).fetchone()
        self.assertIsNotNone(row)
        spatial = json.loads(row["spatial_json"])
        self.assertEqual(spatial["u2ml"]["position_m"], [123.5, -42.0, 8.25])
        self.assertEqual(spatial["u2ml"]["velocity_mps"], [25.0, 3.0, 0.0])
        self.assertEqual(row["profile"], "drift")
        self.assertEqual(row["area"], "Jackson Heights")
        drive = server.STORE.db.execute(
            """SELECT ds.spatial_json FROM drive_samples ds
               JOIN samples s ON s.id=ds.sample_id
               WHERE s.id=(SELECT MAX(id) FROM samples WHERE config_id=(
                 SELECT id FROM configs WHERE vehicle_id=(SELECT id FROM vehicles WHERE vehicle_key=?)))""",
            (car_key,),
        ).fetchone()
        self.assertIsNotNone(drive)
        self.assertEqual(json.loads(drive["spatial_json"])["u2ml"]["position_m"],
                         [123.5, -42.0, 8.25])

    def test_interaction_report_uses_stored_samples_and_separates_configs(self):
        config_id, vehicle_key = self.create_test_config()
        now = time.time()
        with server.STORE.db:
            vehicle_id = server.STORE.db.execute(
                "SELECT id FROM vehicles WHERE vehicle_key=?", (vehicle_key,)
            ).fetchone()["id"]
            second_config = server.STORE.db.execute(
                """INSERT INTO configs(config_hash,vehicle_id,profile,sliders_json,dyno_custom,
                   build_hash,stance_json,created_at,first_seen,last_seen)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (vehicle_key + "-second", vehicle_id, "circuit",
                 json.dumps({"frontSprings": 0.2, "rearSprings": 0.0}),
                 0, "test-build", "{}", now, now, now),
            ).lastrowid
            session_id = server.STORE.db.execute(
                """INSERT INTO sessions(started_at,vehicle_id,start_config_id,last_seen)
                   VALUES(?,?,?,?)""",
                (now, vehicle_id, config_id, now),
            ).lastrowid
            for i, (cfg, episode, speed, slip) in enumerate((
                (config_id, 101, 150.0, 72.0),
                (config_id, 101, 151.0, 78.0),
                (second_config, 202, 150.0, 18.0),
                (second_config, 202, 151.0, 20.0),
            )):
                server.STORE.db.execute(
                    """INSERT INTO samples(session_id,config_id,received_at,episode_id,
                       speed_kmh,steer,throttle,brake,handbrake,clutch,steer_angle_deg,
                       slip_angle_deg,yaw_rate_dps,lat_g,front_slip_lat,rear_slip_lat,
                       surface,input_device,quality_eligible,quality_reason)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (session_id, cfg, now + i * 0.1, episode, speed, 0.7, 0.6,
                     0.0, 0.0, 0.0, 34.0, slip, 105.0, 1.2, 0.2, 0.4,
                     "asphalt", "keyboard", 1, "valid"),
                )
        report = server.STORE.interaction_report(vehicle_key=vehicle_key)
        self.assertTrue(report["available"])
        self.assertEqual(report["selected_vehicle_key"], vehicle_key)
        self.assertEqual(report["analyzed_sample_count"], 4)
        self.assertEqual(report["summary"]["group_count"], 2)
        self.assertEqual(
            {row["config_hash"] for row in report["summary"]["groups"]},
            {vehicle_key + "-hash", vehicle_key + "-second"},
        )
        self.assertTrue(any(row["contains_high_slip_or_yaw"]
                            for row in report["summary"]["groups"]))
        self.assertEqual(len(report["windows"]), 2)
        self.assertEqual(report["episode_count"], 2)
        self.assertEqual(report["window_count"], 2)
        self.assertEqual(report["reference_source"],
                         "maximum_observed_in_database_per_build_and_profile")
        other_config, other_key = self.create_test_config()
        other_vehicle_id = server.STORE.db.execute(
            "SELECT id FROM vehicles WHERE vehicle_key=?", (other_key,)
        ).fetchone()["id"]
        other_session = server.STORE.db.execute(
            "INSERT INTO sessions(started_at,vehicle_id,start_config_id,last_seen) VALUES(?,?,?,?)",
            (now + 10, other_vehicle_id, other_config, now + 10),
        ).lastrowid
        with server.STORE.db:
            server.STORE.db.execute(
                """INSERT INTO samples(session_id,config_id,received_at,episode_id,speed_kmh,
                   steer,throttle,surface,input_device,quality_eligible,quality_reason)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (other_session, other_config, now + 10, 303, 80.0, 0.5, 0.5,
                 "asphalt", "keyboard", 1, "valid"),
            )
        all_vehicles = server.STORE.interaction_report(vehicle_key=vehicle_key)
        all_vehicle_keys = {v["vehicle_key"] for v in all_vehicles["vehicles"]}
        self.assertIn(vehicle_key, all_vehicle_keys)
        self.assertIn(other_key, all_vehicle_keys)
        other_report = server.STORE.interaction_report(vehicle_key=other_key)
        self.assertEqual(other_report["analyzed_sample_count"], 1)
        self.assertEqual(other_report["episode_count"], 1)


def tearDownModule() -> None:
    # Another test module may have restored the process environment already.
    if os.environ.get("LOCALAPPDATA") == _test_data.name:
        if _original_localappdata is None:
            os.environ.pop("LOCALAPPDATA", None)
        else:
            os.environ["LOCALAPPDATA"] = _original_localappdata
    if str(SERVICE_DIR) in sys.path:
        sys.path.remove(str(SERVICE_DIR))
    _test_data.cleanup()


if __name__ == "__main__":
    unittest.main()
