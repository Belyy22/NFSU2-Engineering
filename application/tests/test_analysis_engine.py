from __future__ import annotations

import unittest
import sys
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1] / "service"
sys.path.insert(0, str(SERVICE_DIR))

from analysis_engine import (\n    control_signature, speed_partition, summarize_interactions,\n    segment_interaction_windows,\n)


class SpeedPartitionTests(unittest.TestCase):
    def test_broad_and_micro_bands_scale_with_vehicle_reference(self):
        result = speed_partition(150, 300)
        self.assertEqual(result["broad_band"], "medium")
        self.assertEqual(result["micro_min_kmh"], 150)
        self.assertEqual(result["micro_max_kmh"], 165)

    def test_speed_above_reference_is_retained(self):
        result = speed_partition(315, 300)
        self.assertTrue(result["above_reference"])
        self.assertEqual(result["micro_index"], 63)

    def test_invalid_speed_reference_returns_no_partition(self):
        self.assertIsNone(speed_partition(80, None))
        self.assertIsNone(speed_partition(80, 0))


class InteractionSummaryTests(unittest.TestCase):
    def test_combined_controls_are_preserved(self):
        sample = {"steer": 0.8, "throttle": 0.7, "brake": 0.0,
                  "handbrake": 0.0, "clutch": 0.4}
        self.assertEqual(
            control_signature(sample), "steer-right+throttle+clutch"
        )

    def test_high_drift_is_not_filtered_and_frames_do_not_count_as_tests(self):
        samples = [
            {"episode_id": 10, "speed_kmh": 150, "steer": 0.8,
             "throttle": 0.7, "yaw_rate_dps": 110, "slip_angle_deg": 78,
             "steer_angle_deg": 35, "lat_g": 1.4, "surface": "asphalt",
             "input_device": "keyboard"},
            {"episode_id": 10, "speed_kmh": 151, "steer": 0.8,
             "throttle": 0.7, "yaw_rate_dps": 120, "slip_angle_deg": 82,
             "steer_angle_deg": 36, "lat_g": 1.5, "surface": "asphalt",
             "input_device": "keyboard"},
            {"episode_id": 11, "speed_kmh": 152, "steer": 0.8,
             "throttle": 0.7, "yaw_rate_dps": 100, "slip_angle_deg": 70,
             "steer_angle_deg": 34, "lat_g": 1.3, "surface": "asphalt",
             "input_device": "keyboard"},
        ]
        result = summarize_interactions(samples, 300)
        self.assertEqual(result["analyzed_sample_count"], 3)
        self.assertEqual(result["group_count"], 1)
        group = result["groups"][0]
        self.assertEqual(group["sample_count"], 3)
        self.assertEqual(group["independent_episode_count"], 2)
        self.assertTrue(group["contains_high_slip_or_yaw"])
        self.assertEqual(group["avg_abs_slip_angle_deg"], (78 + 82 + 70) / 3)

    def test_speed_and_control_contexts_are_not_mixed(self):
        samples = [
            {"episode_id": 1, "speed_kmh": 80, "steer": 0.5},
            {"episode_id": 2, "speed_kmh": 160, "steer": 0.5},
            {"episode_id": 3, "speed_kmh": 160, "steer": 0.5, "brake": 0.8},
            {"episode_id": 4, "speed_kmh": None, "steer": 0.5},
        ]
        result = summarize_interactions(samples, 300)
        self.assertEqual(result["analyzed_sample_count"], 3)
        self.assertEqual(result["missing_speed_sample_count"], 1)
        self.assertEqual(result["group_count"], 3)


if __name__ == "__main__":
    unittest.main()
