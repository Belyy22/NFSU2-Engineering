from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1] / "service"
sys.path.insert(0, str(SERVICE_DIR))

from response_model import classify_situation, summarize_response_profiles, classify_capture_quality


class ResponseProfileTests(unittest.TestCase):
    def _sample(self, config_id=1, index=0, **overrides):
        row = {
            "config_id": config_id, "episode_id": config_id * 10,
            "received_at": float(index) / 10, "quality_eligible": 1,
            "quality_reason": "valid", "speed_kmh": 60 + index,
            "throttle": 0.8, "brake": 0.0, "handbrake": 0.0,
            "steer_angle_deg": 0.0, "slip_angle_deg": 2.0,
            "yaw_rate_dps": 1.0, "lat_g": 0.1, "lon_g": 0.5,
            "front_slip_lat": 0.2, "rear_slip_lat": 0.3,
            "front_slip_long": 0.1, "front_grip": 1.0, "rear_grip": 1.1,
            "roll_rate_dps": 1.0, "pitch_rate_dps": 0.5,
            "airborne": 0, "ground_count": 4,
        }
        row.update(overrides)
        return row

    def test_classifies_countersteer_and_drift_without_rejecting_them(self):
        counter = self._sample(steer_angle_deg=12, yaw_rate_dps=-20, slip_angle_deg=12)
        drift = self._sample(steer_angle_deg=8, yaw_rate_dps=20, slip_angle_deg=16)
        self.assertEqual(classify_situation(counter), "countersteer")
        self.assertEqual(classify_situation(drift), "drift")

    def test_profiles_are_grouped_by_configuration_situation_and_speed(self):
        configs = [
            {"id": 1, "config_hash": "a", "build_hash": "build", "profile": "circuit",
             "sliders_json": json.dumps({"frontSprings": -0.2}), "mass": 1200},
            {"id": 2, "config_hash": "b", "build_hash": "build", "profile": "circuit",
             "sliders_json": json.dumps({"frontSprings": 0.2}), "mass": 1200},
        ]
        samples = []
        for i in range(30):
            samples.append(self._sample(1, i, speed_kmh=20 + i,
                                        steer_angle_deg=10, yaw_rate_dps=15,
                                        slip_angle_deg=12))
            samples.append(self._sample(2, i, speed_kmh=100 + i,
                                        brake=0.6, throttle=0.0,
                                        steer_angle_deg=0, yaw_rate_dps=0))
        result = summarize_response_profiles(configs, samples, 1200)
        self.assertTrue(result["available"])
        self.assertEqual(result["configurations"], 2)
        self.assertEqual(result["eligible_samples"], 60)
        self.assertTrue(any(p["situation"] == "drift" for p in result["profiles"]))
        self.assertTrue(any(p["situation"] == "braking" for p in result["profiles"]))
        self.assertTrue(any(p["speed_band"] == "high" for p in result["profiles"]))
        self.assertEqual(result["vehicle_mass_feed"], 1200)
        drift = next(p for p in result["profiles"] if p["situation"] == "drift")
        self.assertEqual(drift["metrics"]["slip_angle_abs_deg"]["count"], drift["sample_count"])

    def test_capture_quality_excludes_only_impact_and_exact_500ms_window(self):
        reason, eligible, until = classify_capture_quality(
            True, False, 10.0, 0.0, ground_count=4)
        self.assertEqual((reason, eligible), ("impact", 0))
        self.assertEqual(until, 10.5)
        reason, eligible, next_until = classify_capture_quality(
            False, False, 10.49, until, airborne=True, ground_count=1,
            autopilot=True, replay=True)
        self.assertEqual((reason, eligible), ("post-impact recovery", 0))
        self.assertEqual(next_until, 10.5)
        for kwargs, expected in [
            ({"airborne": True, "ground_count": 1}, ("airborne", 1)),
            ({"ground_count": 2}, ("insufficient wheel contact", 1)),
            ({"autopilot": True, "ground_count": 4}, ("autopilot", 1)),
            ({"replay": True, "ground_count": 4}, ("replay", 1)),
        ]:
            reason, eligible, _ = classify_capture_quality(
                False, False, 10.5, until, **kwargs)
            self.assertEqual((reason, eligible), expected)

    def test_only_impact_and_post_impact_samples_are_excluded(self):
        configs = [{"id": 1, "config_hash": "a", "build_hash": "b", "profile": "circuit",
                    "sliders_json": "{}", "mass": None}]
        samples = [
            self._sample(1, 0),
            self._sample(1, 1, quality_eligible=0, quality_reason="impact"),
            self._sample(1, 2, quality_eligible=0, quality_reason="post-impact recovery"),
            self._sample(1, 3, quality_eligible=0, quality_reason="airborne", airborne=1),
            self._sample(1, 4, quality_eligible=0, quality_reason="insufficient wheel contact",
                         ground_count=2),
        ]
        result = summarize_response_profiles(configs, samples)
        self.assertEqual(result["eligible_samples"], 3)
        self.assertTrue(any(p["situation"] == "airborne" for p in result["profiles"]))
        self.assertTrue(any(p["situation"] == "partial_contact" for p in result["profiles"]))

    def test_recommendations_identify_low_coverage_observed_slider_levels(self):
        configs = [
            {"id": 1, "config_hash": "a", "build_hash": "b", "profile": "circuit",
             "sliders_json": json.dumps({"frontSprings": -0.2}), "mass": 1000},
            {"id": 2, "config_hash": "b", "build_hash": "b", "profile": "circuit",
             "sliders_json": json.dumps({"frontSprings": 0.2}), "mass": 1000},
        ]
        samples = [self._sample(1, i) for i in range(20)] + [self._sample(2, 0)]
        result = summarize_response_profiles(configs, samples, 1000)
        self.assertTrue(result["recommendations"])
        self.assertEqual(result["recommendations"][0]["value"], 0.2)
        self.assertEqual(result["recommendations"][0]["sample_count"], 1)


if __name__ == "__main__":
    unittest.main()
