from __future__ import annotations

import unittest
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
EXTENSION = APP_ROOT / "extension"


class BridgeDiagnosticsTests(unittest.TestCase):
    def test_bridge_reports_real_capture_stages_and_batch_results(self) -> None:
        bridge = (EXTENSION / "bridge.js").read_text(encoding="utf-8")
        worker = (EXTENSION / "service-worker.js").read_text(encoding="utf-8")
        popup = (EXTENSION / "popup.js").read_text(encoding="utf-8")

        self.assertIn("NFSU2_BRIDGE_STATUS", bridge)
        self.assertIn("acceptedCount", bridge)
        self.assertIn("sentCount", bridge)
        self.assertIn("lastHttpStatus", bridge)
        self.assertIn("NFSU2_BRIDGE_STATUS", worker)
        self.assertIn("NFSU2_GET_BRIDGE_STATUS", worker)
        self.assertIn("NFSU2_GET_BRIDGE_STATUS", popup)
        self.assertIn("Capturando:", popup)
        self.assertIn("HTTP 413", popup)

    def test_feed_subscription_recovers_when_car_messages_go_stale(self) -> None:
        bridge = (EXTENSION / "bridge.js").read_text(encoding="utf-8")
        self.assertIn("Date.now() - lastCarAt > 2500", bridge)
        self.assertIn("setInterval", bridge)
        # A feed-ready event must not permanently disable the recovery timer.
        ready_handler = bridge.split("message.nfsu2 === 'feed-ready'", 1)[1].split(
            "message.nfsu2 === 'route'", 1
        )[0]
        self.assertNotIn("clearInterval", ready_handler)
        self.assertNotIn("retryTimer = null", ready_handler)

    def test_reinjection_reuses_controller_instead_of_silently_returning(self) -> None:
        bridge = (EXTENSION / "bridge.js").read_text(encoding="utf-8")
        self.assertIn("existing.version === 2", bridge)
        self.assertIn("existing.reconnect()", bridge)


if __name__ == "__main__":
    unittest.main()
