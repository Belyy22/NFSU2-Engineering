from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1] / "service"
sys.path.insert(0, str(SERVICE_DIR))

from prediction_engine import predict_effects, summarize_observed_behavior, classify_scope_identity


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

    def test_configs_with_different_driving_contexts_can_be_compared(self):
        configs, samples = fixture_data()
        # Each setup was driven in different activity/surface/device/map contexts.
        # A comparison must not require an identical context to recur.
        for row in samples:
            config_id = row["config_id"]
            row["activity"] = {1: "acceleration", 2: "turn-left", 3: "braking"}[config_id]
            row["surface"] = f"surface-{config_id}"
            row["input_device"] = f"device-{config_id}"
            row["map"] = f"map-{config_id}"
        result = predict_effects(
            configs, samples,
            {"frontSprings": 0.0, "rearSprings": 0.0},
            {"frontSprings": 0.5, "rearSprings": 0.0})
        speed = next(item for item in result["effects"] if item["metric"] == "speed_avg_kmh")
        self.assertEqual(speed["contributions"][0]["status"], "quantified")
        self.assertEqual(speed["contributions"][0]["pair_count"], 3)
        self.assertGreater(result["qualified_contexts"], 0)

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
        self.assertIn("mismo vehículo y paquete", result["note"])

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

    def test_capture_scope_identity_classifies_package_and_profile_mismatches(self):
        self.assertEqual(classify_scope_identity("build-a", "circuit", "build-a", "circuit"),
                         "paquete y perfil actuales")
        self.assertEqual(classify_scope_identity("build-a", "circuit", "build-a", "street"),
                         "mismo paquete; otro perfil")
        self.assertEqual(classify_scope_identity("build-a", "circuit", "build-b", "circuit"),
                         "mismo perfil; otro paquete")
        self.assertEqual(classify_scope_identity("build-a", "circuit", "build-b", "street"),
                         "paquete y perfil diferentes")

    def test_episode_qualification_diagnostics_explain_each_threshold(self):
        from prediction_engine import summarize_episode_qualification
        groups = [
            {"episode_id": 1, "sample_count": 8, "first_at": 0.0, "last_at": 0.6},
            {"episode_id": 2, "sample_count": 7, "first_at": 1.0, "last_at": 2.0},
            {"episode_id": 3, "sample_count": 8, "first_at": 3.0, "last_at": 3.5},
            {"episode_id": 4, "sample_count": 8, "first_at": 4.0, "last_at": 4.7},
        ]
        result = summarize_episode_qualification(groups)
        self.assertEqual(result["candidate_contexts"], 4)
        self.assertEqual(result["qualified_contexts"], 2)
        self.assertEqual(result["qualified_episodes"], 2)
        self.assertEqual(result["too_few_samples_contexts"], 1)
        self.assertEqual(result["too_short_duration_contexts"], 1)

    def test_ineligible_and_short_episodes_do_not_contribute(self):
        configs, samples = fixture_data()
        samples = [dict(row, quality_eligible=0) for row in samples]
        result = predict_effects(configs, samples,
                                 {"frontSprings": 0.0, "rearSprings": 0.0},
                                 {"frontSprings": 0.5, "rearSprings": 0.0})
        speed = next(item for item in result["effects"] if item["metric"] == "speed_avg_kmh")
        self.assertEqual(speed["combined_status"], "unavailable")


    def test_vehicle_history_describes_dominant_setup_even_when_current_scope_is_empty(self):
        configs = [
            {"id": 1, "config_hash": "historic-config", "build_hash": "old-build",
             "profile": "street", "sliders_json": json.dumps({"frontSprings": 0.4})},
            {"id": 2, "config_hash": "current-config", "build_hash": "new-build",
             "profile": "circuit", "sliders_json": json.dumps({"frontSprings": 0.0})},
        ]
        _, samples = fixture_data()
        samples = [dict(row, config_id=1) for row in samples]
        result = summarize_observed_behavior(
            configs, samples, preferred_build_hash="new-build", preferred_profile="circuit")
        self.assertTrue(result["available"])
        self.assertEqual(result["build_hash"], "old-build")
        self.assertEqual(result["profile"], "street")
        self.assertEqual(result["episode_count"], 6)
        self.assertEqual(result["sample_count"], 48)
        values = {item["metric"]: item["value"] for item in result["metrics"]}
        self.assertIsNotNone(values["speed_avg_kmh"])
        self.assertIsNotNone(values["positive_accel_g"])
        self.assertIsNotNone(values["lateral_g_abs"])
        self.assertNotEqual(values["positive_accel_g"], values["lateral_g_abs"])

    def test_observed_behavior_does_not_mix_different_configurations(self):
        configs = [
            {"id": 1, "config_hash": "dominant", "build_hash": "build-a",
             "profile": "street", "sliders_json": json.dumps({"frontSprings": 0.2})},
            {"id": 2, "config_hash": "minority", "build_hash": "build-b",
             "profile": "street", "sliders_json": json.dumps({"frontSprings": -0.8})},
        ]
        _, samples = fixture_data()
        dominant = [dict(row, config_id=1) for row in samples]
        minority = [dict(row, config_id=2, episode_id=1000 + row["episode_id"])
                    for row in samples[:8]]
        result = summarize_observed_behavior(configs, dominant + minority)
        self.assertEqual(result["config_hash"], "dominant")
        self.assertEqual(result["episode_count"], 6)


if __name__ == "__main__":
    unittest.main()
