from __future__ import annotations

import importlib.util
import json
import logging
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

APP_ROOT = Path(__file__).resolve().parents[1]
SERVICE_DIR = APP_ROOT / "service"
_original_localappdata = os.environ.get("LOCALAPPDATA")
_test_data = tempfile.TemporaryDirectory(prefix="nfsu2-auth-test-")
os.environ["LOCALAPPDATA"] = _test_data.name
sys.path.insert(0, str(SERVICE_DIR))
_server_spec = importlib.util.spec_from_file_location(
    "nfsu2_test_server", SERVICE_DIR / "server.py"
)
server = importlib.util.module_from_spec(_server_spec)
assert _server_spec and _server_spec.loader
_server_spec.loader.exec_module(server)
import auth as auth_module


class AuthHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not str(server.DB_PATH).startswith(_test_data.name):
            raise AssertionError("Authentication tests must use temporary app data")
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

    def request(self, path: str, *, method: str = "GET", origin: str,
                body: object | None = None, token: str | None = None,
                extra_headers: dict[str, str] | None = None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Origin": origin}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if token is not None:
            headers["X-Bridge-Token"] = token
        if extra_headers:
            headers.update(extra_headers)
        request = Request(
            self.base_url + path, data=data, headers=headers, method=method
        )
        try:
            with urlopen(request, timeout=3) as response:
                payload = response.read()
                return response.status, json.loads(payload) if payload else {}
        except HTTPError as error:
            with error:
                payload = error.read()
                return error.code, json.loads(payload) if payload else {}

    def test_pairing_authentication_rotation_and_persistence(self) -> None:
        code_status, pairing = self.request(
            "/api/pairing", origin=self.local_origin
        )
        self.assertEqual(code_status, 200)

        status, first = self.request(
            "/api/pair", method="POST", origin=server.EXTENSION_ORIGIN,
            body={"code": pairing["code"]},
        )
        self.assertEqual(status, 200)
        first_token = first["token"]
        self.assertEqual(len(first_token), 43)

        stored = auth_module.ProtectedTokenStore(
            server.DATA_DIR / "bridge-token.dpapi"
        )
        self.assertTrue(stored.accepts(first_token))
        self.assertNotIn(
            first_token.encode("ascii"),
            (server.DATA_DIR / "bridge-token.dpapi").read_bytes(),
        )

        status, _ = self.request(
            "/api/pair", method="POST", origin=server.EXTENSION_ORIGIN,
            body={"code": pairing["code"]},
        )
        self.assertEqual(status, 403)

        status, result = self.request(
            "/api/ingest", method="POST", origin=server.EXTENSION_ORIGIN,
            body={"samples": []}, token=first_token,
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["stored"], 0)

        self.assertEqual(
            self.request(
                "/api/pairing/regenerate", method="POST",
                origin=self.local_origin,
            )[0],
            200,
        )
        _, replacement_code = self.request(
            "/api/pairing", origin=self.local_origin
        )
        status, second = self.request(
            "/api/pair", method="POST", origin=server.EXTENSION_ORIGIN,
            body={"code": replacement_code["code"]},
        )
        self.assertEqual(status, 200)
        self.assertNotEqual(first_token, second["token"])
        self.assertFalse(server.AUTH.tokens.accepts(first_token))
        self.assertTrue(server.AUTH.tokens.accepts(second["token"]))

    def test_pairing_rejects_untrusted_origins_and_bad_tokens(self) -> None:
        self.assertEqual(
            self.request("/api/pairing", origin="https://attacker.example")[0],
            403,
        )
        self.assertEqual(
            self.request(
                "/api/ingest", method="OPTIONS",
                origin=server.EXTENSION_ORIGIN,
                extra_headers={
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type,x-bridge-token",
                    "Access-Control-Request-Private-Network": "true",
                },
            )[0],
            204,
        )
        self.assertEqual(
            self.request(
                "/api/ingest", method="OPTIONS",
                origin="https://attacker.example",
                extra_headers={"Access-Control-Request-Method": "POST"},
            )[0],
            403,
        )
        status, _ = self.request(
            "/api/ingest", method="POST", origin=server.EXTENSION_ORIGIN,
            body={"samples": []}, token="not-the-token",
        )
        self.assertEqual(status, 403)


class AuthUnitTests(unittest.TestCase):
    def test_expired_pairing_code_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="nfsu2-expired-code-") as directory:
            manager = auth_module.AuthManager(Path(directory) / "token.dpapi")
            code = manager.current_code()
            with patch("auth.time.monotonic", return_value=10**9):
                self.assertIsNone(manager.pair(code))

    def test_service_restart_regenerates_pending_code(self) -> None:
        with tempfile.TemporaryDirectory(prefix="nfsu2-restart-code-") as directory:
            path = Path(directory) / "token.dpapi"
            previous = auth_module.AuthManager(path).current_code()
            regenerated = auth_module.AuthManager(path).current_code()
            self.assertNotEqual(previous, regenerated)

    def test_pairing_code_locks_after_repeated_bad_attempts(self) -> None:
        with tempfile.TemporaryDirectory(prefix="nfsu2-code-lock-") as directory:
            manager = auth_module.AuthManager(Path(directory) / "token.dpapi")
            code = manager.current_code()
            for _ in range(auth_module.PAIRING_MAX_ATTEMPTS):
                self.assertIsNone(manager.pair("incorrect-code"))
            self.assertIsNone(manager.pair(code))
            self.assertNotEqual(manager.current_code(), code)

    def test_manifest_key_derives_a_stable_chromium_origin(self) -> None:
        first = auth_module.extension_origin(
            APP_ROOT / "extension" / "manifest.json"
        )
        second = auth_module.extension_origin(
            APP_ROOT / "extension" / "manifest.json"
        )
        self.assertEqual(first, second)
        self.assertRegex(first, r"^chrome-extension://[a-p]{32}$")

    def test_schema_migration_preserves_existing_rows(self) -> None:
        with tempfile.TemporaryDirectory(prefix="nfsu2-migration-test-") as directory:
            db_path = Path(directory) / "migration.sqlite3"
            connection = sqlite3.connect(db_path)
            connection.executescript(
                """
                CREATE TABLE configs(id INTEGER PRIMARY KEY);
                CREATE TABLE samples(id INTEGER PRIMARY KEY);
                CREATE TABLE episodes(id INTEGER PRIMARY KEY);
                CREATE TABLE drive_samples(id INTEGER PRIMARY KEY);
                INSERT INTO configs(id) VALUES(11);
                INSERT INTO samples(id) VALUES(22);
                INSERT INTO episodes(id) VALUES(33);
                INSERT INTO drive_samples(id) VALUES(44);
                """
            )
            store = server.Store.__new__(server.Store)
            store.db = connection
            store._migrate_schema()
            self.assertEqual(
                connection.execute("SELECT id FROM configs").fetchone()[0], 11
            )
            self.assertEqual(
                connection.execute("SELECT id FROM samples").fetchone()[0], 22
            )
            self.assertEqual(
                connection.execute("SELECT id FROM episodes").fetchone()[0], 33
            )
            self.assertEqual(
                connection.execute("SELECT id FROM drive_samples").fetchone()[0], 44
            )
            self.assertIn(
                "feed_probe_json",
                {
                    row[1]
                    for row in connection.execute("PRAGMA table_info(drive_samples)")
                },
            )
            connection.close()


def tearDownModule() -> None:
    if _original_localappdata is None:
        os.environ.pop("LOCALAPPDATA", None)
    else:
        os.environ["LOCALAPPDATA"] = _original_localappdata
    if str(SERVICE_DIR) in sys.path:
        sys.path.remove(str(SERVICE_DIR))
    logging.shutdown()
    _test_data.cleanup()


if __name__ == "__main__":
    unittest.main()
