from __future__ import annotations

import importlib.util
import json
import logging
import os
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
            "/api/learning", "/api/changes",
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
