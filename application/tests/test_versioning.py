from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]


class VersioningTests(unittest.TestCase):
    def test_manifest_uses_version_derived_from_canonical_file(self) -> None:
        canonical = (APP_ROOT / "VERSION.txt").read_text(encoding="utf-8").strip()
        manifest = json.loads(
            (APP_ROOT / "extension" / "manifest.json").read_text(encoding="utf-8")
        )
        match = re.fullmatch(r"(\d+\.\d+\.\d+)(?:[-.]([0-9A-Za-z.-]+))?", canonical)
        self.assertIsNotNone(match)
        self.assertEqual(manifest["version"], match.group(1))
        self.assertEqual(manifest["version_name"], canonical)
        self.assertTrue(manifest["key"])

    def test_server_and_ui_do_not_embed_stale_application_versions(self) -> None:
        server_source = (APP_ROOT / "service" / "server.py").read_text(
            encoding="utf-8"
        )
        dashboard = (APP_ROOT / "service" / "dashboard" / "index.html").read_text(
            encoding="utf-8"
        )
        dashboard_styles = (APP_ROOT / "service" / "dashboard" / "style.css").read_text(
            encoding="utf-8"
        )
        popup = (APP_ROOT / "extension" / "popup.html").read_text(encoding="utf-8")
        self.assertIn('APP_ROOT / "VERSION.txt"', server_source)
        self.assertIn('id="appVersion"', dashboard)
        self.assertIn('id="appVersionFooter"', dashboard)
        self.assertIn('id="version"', popup)
        self.assertNotIn("0.6.4", server_source + dashboard + dashboard_styles + popup)
        self.assertNotIn("0.5.0", popup)


if __name__ == "__main__":
    unittest.main()
