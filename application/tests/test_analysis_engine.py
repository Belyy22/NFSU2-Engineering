from __future__ import annotations

import sys
import unittest
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1] / "service"
sys.path.insert(0, str(SERVICE_DIR))

from analysis_engine import (
    control_signature,
    speed_partition,
    summarize_interactions,
    segment_interaction_windows,
    classify_temporal_window,
)


class SpeedPartitionTests(unittest.TestCase):
    def test_broad_and_micro_bands_scale_with_vehicle_reference(self):
        result = speed_partition(150, 300)
        self.assertEqual(result["broad_band"], "medium")
        self.assertEqual(result["micro_min_kmh"], 150)
        self.assertEqual(result["micro_max_kmh"], 165)

    def test_speed_above_reference_is_retained(self):
        result = speed_partition(315, 300)
        self.assertTrue(result["above_reference"])
        self.assertEqual(result["micro_index"], 21)

    def test_invalid_speed_reference_returns_no_partition(self):
        self.assertIsNone(speed_partition(80, None))
        self.assertIsNone(speed_partition(80, 0))


class TemporalLayerTests(unittest.TestCase):
    def test_ten_second_boundary_is_instantaneous(self):
        self.assertEqual(classify_temporal_window(0)["layer"], "instantaneous")
        self.assertEqual(classify_temporal_window(10)["layer"], "instantaneous")
        self.assertEqual(classify_temporal_window(10.001)["layer"], "prolonged")

    def test_temporal_classification_does_not_discard_short_fragments(self):
        windows = segment_interaction_windows([
            {"episode_id": 1, "received_at": 1.0, "speed_kmh": 80},
            {"episode_id": 1, "received_at": 1.1, "speed_kmh": 82},
        ], 200)
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0]["analysis_layer"], "instantaneous")
        self.assertTrue(windows[0]["is_fragment"])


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
        self.assertAlmostEqual(group["avg_abs_slip_angle_deg"], (78 + 82 + 70) / 3)

    def test_near_stationary_samples_are_counted_but_not_removed(self):
        samples = [
            {"episode_id": 15, "speed_kmh": 0.0, "clutch": 1.0},
            {"episode_id": 15, "speed_kmh": 2.0, "clutch": 1.0},
            {"episode_id": 16, "speed_kmh": 12.0, "throttle": 0.5},
        ]
        result = summarize_interactions(samples, 300)
        group = next(g for g in result["groups"] if g["control_signature"] == "clutch")
        self.assertEqual(group["sample_count"], 2)
        self.assertEqual(group["below_3_5_kmh_sample_count"], 2)
        self.assertEqual(group["min_speed_kmh"], 0.0)
        self.assertEqual(group["max_speed_kmh"], 2.0)

    def test_different_configurations_are_never_merged(self):
        samples = [
            {"episode_id": 1, "speed_kmh": 150, "steer": 0.5, "config_hash": "factory"},
            {"episode_id": 2, "speed_kmh": 151, "steer": 0.5, "config_hash": "modified"},
        ]
        result = summarize_interactions(samples, 300)
        self.assertEqual(result["group_count"], 2)
        self.assertEqual({g["config_hash"] for g in result["groups"]}, {"factory", "modified"})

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

    def test_countersteer_is_measured_inside_one_window(self):
        samples = [
            {"episode_id": 5, "received_at": 1.0, "speed_kmh": 150,
             "steer": 0.7, "throttle": 0.6, "yaw_rate_dps": 100,
             "slip_angle_deg": 65, "surface": "asphalt", "input_device": "keyboard"},
            {"episode_id": 5, "received_at": 1.1, "speed_kmh": 151,
             "steer": -0.6, "throttle": 0.6, "yaw_rate_dps": 110,
             "slip_angle_deg": 72, "surface": "asphalt", "input_device": "keyboard"},
        ]
        windows = segment_interaction_windows(samples, 300)
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0]["steering_direction_reversals"], 1)
        self.assertEqual(windows[0]["steering_start_direction"], "right")
        self.assertEqual(windows[0]["steering_end_direction"], "left")
        self.assertTrue(windows[0]["high_slip_or_yaw_observed"])

    def test_window_tracks_speed_bins_and_control_changes_without_splitting_episode(self):
        samples = [
            {"episode_id": 77, "received_at": 1.0, "speed_kmh": 150,
             "steer": 0.7, "throttle": 0.7, "slip_angle_deg": 35},
            {"episode_id": 77, "received_at": 1.1, "speed_kmh": 170,
             "steer": -0.6, "throttle": 0.0, "slip_angle_deg": 52},
            {"episode_id": 77, "received_at": 1.2, "speed_kmh": 185,
             "steer": -0.5, "brake": 0.4, "slip_angle_deg": 60},
        ]
        windows = segment_interaction_windows(samples, 300)
        self.assertEqual(len(windows), 1)
        window = windows[0]
        self.assertEqual(window["sample_count"], 3)
        self.assertEqual(window["control_signature_start"], "steer-right+throttle")
        self.assertEqual(window["control_signature_end"], "steer-left+brake")
        self.assertEqual(window["control_signature_changes"], 2)
        self.assertEqual(window["steering_direction_reversals"], 1)
        self.assertEqual(window["micro_index_start"], 10)
        self.assertEqual(window["micro_index_end"], 12)
        self.assertFalse(window["is_fragment"])

    def test_one_sample_window_is_marked_as_fragment_not_discarded(self):
        windows = segment_interaction_windows([
            {"episode_id": 78, "received_at": 1.0, "speed_kmh": 100}
        ], 300)
        self.assertEqual(len(windows), 1)
        self.assertTrue(windows[0]["is_fragment"])
        self.assertEqual(windows[0]["sample_count"], 1)

    def test_temporal_window_tracks_slip_growth_and_speed_outcome(self):
        samples = [
            {"episode_id": 6, "received_at": 2.0, "speed_kmh": 150,
             "steer": 0.7, "throttle": 0.6, "yaw_rate_dps": 80,
             "slip_angle_deg": 20},
            {"episode_id": 6, "received_at": 2.1, "speed_kmh": 151,
             "steer": 0.7, "throttle": 0.6, "yaw_rate_dps": 95,
             "slip_angle_deg": 45},
        ]
        windows = segment_interaction_windows(samples, 300)
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0]["slip_delta_deg"], 25)
        self.assertEqual(windows[0]["speed_delta_kmh"], 1)


if __name__ == "__main__":
    unittest.main()
