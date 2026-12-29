from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1] / "service"
sys.path.insert(0, str(SERVICE_DIR))

from prediction_engine import predict_effects


def fixture_data():
    configs = []
    samples = []
    for config_id, slider in enumerate((-1.0, 0.0, 1.0), start=1):
        configs.append({"id": config_id, "sliders_json": json.dumps({"frontSprings": slider, "rearSprings": 0.0})})
        for episode_id in (config_id * 10, config_id * 10 + 1):
            for index in range(8):
                samples.append({
                    "config_id": config_id, "episode_id": episode_id,
                    "received_at": episode_id * 10 + index * 0.1,
                    "activity": "acceleration", "surface": "asphalt",
                    "input_device": "keyboard", "map": "test-track",
                    "quality_eligible": 1, "speed_kmh": 100 + slider * 10 + index,
                    "throttle": 0.8, "brake": 0.0, "lon_g": 1.0 + slider * 0.1,
                    "steer_angle_deg": 5.0, "yaw_rate_dps": 20 + slider * 2,
                    "lat_g": 0.5 + slider * 0.05, "slip_angle_deg": 8 + slider,
                    "front_slip_lat": 0.2, "rear_slip_lat": 0.3,
                    "front_slip_long": 0.1, "rear_slip_long": 0.15,
                    "front_grip": 1.0 + slider * 0.1, "rear_grip": 1.2 + slider * 0.1,
                    "front_susp": 0.5 + slider * 0.2, "rear_susp": 0.6 + slider * 0.1,
                    "ground_count": 4, "roll_rate_dps": 1.0, "pitch_rate_dps": 0.5,
                })
    return configs, samples


class PredictionEngineTests(unittest.TestCase):
    def test_single_parameter_matched_history_quantifies_direction_and_delta(self):
        configs, samples = fixture_data()
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.5, "rearSprings": 0.0})
        speed = next(item for item in result["effects"] if item["metric"] == "speed_avg_kmh")
        contribution = speed["contributions"][0]
        self.assertEqual(contribution["status"], "quantified")
        self.assertEqual(contribution["trend"], "+")
        self.assertAlmostEqual(contribution["delta"], 5.0, places=5)
        self.assertEqual(contribution["confidence"], "media")
        self.assertEqual(contribution["pair_count"], 3)

    def test_no_comparable_configuration_returns_no_estimate(self):
        configs, samples = fixture_data()
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.5, "rearSprings": 0.0})
        # The proposal is inside the observed range, but the comparison requires
        # configs that differ only in the parameter being evaluated.
        configs = [{"id": 1, "sliders_json": json.dumps({"frontSprings": -1, "rearSprings": -1})},
                   {"id": 2, "sliders_json": json.dumps({"frontSprings": 1, "rearSprings": 1})}]
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.5, "rearSprings": 0.0})
        speed = next(item for item in result["effects"] if item["metric"] == "speed_avg_kmh")
        self.assertEqual(speed["combined_status"], "unavailable")

    def test_out_of_observed_range_is_not_extrapolated(self):
        configs, samples = fixture_data()
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 1.5, "rearSprings": 0.0})
        speed = next(item for item in result["effects"] if item["metric"] == "speed_avg_kmh")
        self.assertEqual(speed["combined_status"], "out_of_range")
        self.assertIn("Fuera del rango", speed["contributions"][0]["reason"])

    def test_multiple_changed_parameters_are_not_summed_as_independent(self):
        configs, samples = fixture_data()
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.5, "rearSprings": 0.5})
        self.assertEqual(result["changed_parameters"], ["frontSprings", "rearSprings"])
        self.assertTrue(all(item["combined_status"] == "not_estimated" for item in result["effects"] if item["contributions"]))


    def test_suspension_and_grip_feed_metrics_are_estimated_without_fake_units(self):
        configs, samples = fixture_data()
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.5, "rearSprings": 0.0})
        suspension = next(item for item in result["effects"] if item["metric"] == "front_suspension_feed")
        grip = next(item for item in result["effects"] if item["metric"] == "front_grip_feed")
        self.assertEqual(suspension["unit"], "feed")
        self.assertEqual(suspension["contributions"][0]["status"], "quantified")
        self.assertAlmostEqual(suspension["contributions"][0]["delta"], 0.1, places=5)
        self.assertEqual(grip["unit"], "feed")
        self.assertEqual(grip["contributions"][0]["status"], "quantified")


    def test_consistent_zero_effect_is_reported_as_neutral(self):
        configs, samples = fixture_data()
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.5, "rearSprings": 0.0})
        stability = next(item for item in result["effects"] if item["metric"] == "yaw_rate_variability_dps")
        self.assertEqual(stability["combined_status"], "unchanged")
        self.assertEqual(stability["contributions"][0]["trend"], "=")


    def test_thousands_of_samples_from_one_setup_do_not_claim_slider_effect(self):
        configs, samples = fixture_data()
        samples = [dict(row, config_id=1, episode_id=900 + (row["episode_id"] % 2))
                   for row in samples]
        result = predict_effects(configs[:1], samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.5, "rearSprings": 0.0})
        self.assertEqual(result["qualified_configurations"], 1)
        self.assertEqual(result["matched_pair_count"], 0)
        self.assertIn("misma configuración", result["note"])

    def test_two_axis_acceleration_metrics_remain_distinct(self):
        configs, samples = fixture_data()
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.5, "rearSprings": 0.0})
        metrics = {item["metric"] for item in result["effects"]}
        self.assertIn("positive_accel_g", metrics)
        self.assertIn("lateral_g_abs", metrics)


    def test_default_proposal_keeps_single_compact_metric_list(self):
        configs, samples = fixture_data()
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.0, "rearSprings": 0.0})
        self.assertEqual(result["changed_parameters"], [])
        self.assertTrue(result["effects"])
        self.assertTrue(all(item["contributions"][0]["status"] == "unchanged"
                            for item in result["effects"]))

    def test_ineligible_and_short_episodes_do_not_contribute(self):
        configs, samples = fixture_data()
        samples = [dict(row, quality_eligible=0) for row in samples]
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.5, "rearSprings": 0.0})
        speed = next(item for item in result["effects"] if item["metric"] == "speed_avg_kmh")
        self.assertEqual(speed["combined_status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
