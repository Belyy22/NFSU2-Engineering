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
        self.assertIn("existing.version === 5", bridge)
        self.assertIn("existing.reconnect()", bridge)

    def test_per_sample_car_info_preserves_all_mechanical_build_hash_inputs(self) -> None:
        bridge = (EXTENSION / "bridge.js").read_text(encoding="utf-8")
        self.assertIn("upgrades: c.upgrades", bridge)
        self.assertIn("gears: c.gears", bridge)
        self.assertIn("gearRatios: c.gearRatios", bridge)
        self.assertIn("upgrades: carInfo.upgrades", bridge)
        self.assertIn("gears: carInfo.gears", bridge)
        self.assertIn("gearRatios: carInfo.gearRatios", bridge)

    def test_car_info_flushes_even_when_no_world_samples_are_pending(self) -> None:
        bridge = (EXTENSION / "bridge.js").read_text(encoding="utf-8")
        self.assertIn("let infoPending = false", bridge)
        self.assertIn("pending.length === 0 && !infoPending", bridge)
        self.assertIn("infoPending = true", bridge)
        self.assertIn("infoPending = false", bridge)

    def test_capture_sampling_uses_wall_clock_not_game_clock(self) -> None:
        bridge = (EXTENSION / "bridge.js").read_text(encoding="utf-8")
        self.assertIn("lastAcceptedWallAt", bridge)
        self.assertIn("wallNow - lastAcceptedWallAt < 95", bridge)
        self.assertNotIn("lastSampleGameTime", bridge)

    def test_diagnostics_report_server_stored_sample_count_and_feed_freshness(self) -> None:
        bridge = (EXTENSION / "bridge.js").read_text(encoding="utf-8")
        popup = (EXTENSION / "popup.js").read_text(encoding="utf-8")
        self.assertIn("lastBatchStored", bridge)
        self.assertIn("response?.data?.stored", bridge)
        self.assertIn("lastCarAt", popup)
        self.assertIn("lastBatchAt", popup)
        self.assertIn("último lote guardado por servidor", popup)

    def test_modloader_spatial_snapshots_are_received_and_attached_to_samples(self) -> None:
        bridge = (EXTENSION / "bridge.js").read_text(encoding="utf-8")
        popup = (EXTENSION / "popup.js").read_text(encoding="utf-8")
        self.assertIn("engineering-spatial", bridge)
        self.assertIn("position_m", bridge)
        self.assertIn("velocity_mps", bridge)
        self.assertIn("spatialForSample(wallNow)", bridge)
        self.assertIn("spatialAttachedCount", bridge)
        self.assertIn("U2 Mod Loader", popup)

    def test_server_prefers_per_sample_vehicle_identity(self) -> None:
        server = (APP_ROOT / "service" / "server.py").read_text(encoding="utf-8")
        self.assertIn('sample_key=s.get("carKey")', server)
        self.assertIn('sample_model=s.get("carModel")', server)
        self.assertIn('str(info.get("carKey") or "") != str(sample_key)', server)


if __name__ == "__main__":
    unittest.main()
