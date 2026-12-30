"""Descriptive response profiles for NFSU2 Engineering.

Profiles aggregate raw, impact-clean telemetry by mechanical configuration,
relative speed band and driving situation. They are observational summaries;
they do not claim causal effects or calibrated prediction confidence.
"""
from __future__ import annotations

from collections import defaultdict
from math import isfinite, sqrt
from statistics import mean, median
from typing import Any, Iterable, Mapping
import json


IMPACT_REASONS = {"impact", "hard-impact", "light-contact sample", "post-impact recovery"}


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def classify_capture_quality(
    hard_impact: bool,
    light_contact: bool,
    sample_at: float,
    impact_until: float,
    airborne: bool = False,
    ground_count: int | None = None,
    autopilot: bool = False,
    replay: bool = False,
) -> tuple[str, int, float]:
    """Exclude only impact samples and the fixed 500 ms immediately after."""
    if hard_impact or light_contact:
        return "impact", 0, float(sample_at) + 0.50
    if float(sample_at) < float(impact_until):
        return "post-impact recovery", 0, float(impact_until)
    if airborne:
        return "airborne", 1, float(impact_until)
    if ground_count is not None and int(ground_count) < 3:
        return "insufficient wheel contact", 1, float(impact_until)
    if autopilot:
        return "autopilot", 1, float(impact_until)
    if replay:
        return "replay", 1, float(impact_until)
    return "valid", 1, float(impact_until)


def _response_eligible(sample: Mapping[str, Any]) -> bool:
    reason = str(sample.get("quality_reason") or "").strip().lower()
    if reason in IMPACT_REASONS:
        return False
    # New records set quality_eligible for every non-impact sample. For older
    # databases, recover categories previously excluded by the stricter filter.
    if sample.get("quality_eligible"):
        return True
    return reason in {"airborne", "insufficient wheel contact", "autopilot", "replay"}


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    low = int(position)
    high = min(len(ordered) - 1, low + 1)
    weight = position - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def classify_situation(sample: Mapping[str, Any]) -> str:
    """Classify what the car is doing; this is a descriptive stratum, not a filter."""
    if bool(sample.get("airborne")):
        return "airborne"
    ground = _number(sample.get("ground_count"))
    if ground is not None and ground < 3:
        return "partial_contact"
    steer = abs(_number(sample.get("steer_angle_deg")) or 0.0)
    yaw_signed = _number(sample.get("yaw_rate_dps")) or 0.0
    yaw = abs(yaw_signed)
    slip = abs(_number(sample.get("slip_angle_deg")) or 0.0)
    throttle = _number(sample.get("throttle")) or 0.0
    brake = _number(sample.get("brake")) or 0.0
    handbrake = _number(sample.get("handbrake")) or 0.0
    steer_signed = _number(sample.get("steer_angle_deg")) or 0.0
    speed = _number(sample.get("speed_kmh")) or 0.0
    if handbrake > 0.08:
        return "handbrake"
    if steer > 2.0 and yaw > 3.0 and steer_signed * yaw_signed < 0:
        return "countersteer"
    if slip > 8.0 and (yaw > 5.0 or steer > 2.0):
        return "drift"
    if brake > 0.18:
        return "braking_turn" if steer > 2.0 else "braking"
    if throttle > 0.18:
        return "accelerating_turn" if steer > 2.0 else "acceleration"
    if steer > 2.0 or yaw > 3.0:
        return "turning"
    if speed < 3.5:
        return "low_speed"
    return "cruise"


def _sample_metrics(sample: Mapping[str, Any]) -> dict[str, float]:
    def n(key: str) -> float | None:
        return _number(sample.get(key))

    metrics: dict[str, float] = {}
    mapping = {
        "speed_avg_kmh": "speed_kmh",
        "yaw_rate_abs_dps": "yaw_rate_dps",
        "slip_angle_abs_deg": "slip_angle_deg",
        "lateral_g_abs": "lat_g",
        "front_slip_lat_abs": "front_slip_lat",
        "rear_slip_lat_abs": "rear_slip_lat",
        "front_slip_long_abs": "front_slip_long",
        "rear_slip_long_abs": "rear_slip_long",
        "front_grip_feed": "front_grip",
        "rear_grip_feed": "rear_grip",
        "front_suspension_feed": "front_susp",
        "rear_suspension_feed": "rear_susp",
        "ground_contact_wheels": "ground_count",
        "roll_rate_abs_dps": "roll_rate_dps",
        "pitch_rate_abs_dps": "pitch_rate_dps",
    }
    for metric, field in mapping.items():
        value = n(field)
        if value is not None:
            metrics[metric] = abs(value) if metric != "speed_avg_kmh" else value

    steer = n("steer_angle_deg")
    yaw = n("yaw_rate_dps")
    lateral = n("lat_g")
    if steer is not None and abs(steer) >= 3.0 and yaw is not None:
        metrics["yaw_response_dps_per_deg"] = abs(yaw) / abs(steer)
    if steer is not None and abs(steer) >= 3.0 and lateral is not None:
        metrics["lateral_g_per_steer_deg"] = abs(lateral) / abs(steer)

    lon = n("lon_g")
    throttle = n("throttle") or 0.0
    brake = n("brake") or 0.0
    if lon is not None and throttle >= 0.4 and brake < 0.15 and lon > 0:
        metrics["positive_accel_g"] = lon
    if lon is not None and brake >= 0.4 and lon < 0:
        metrics["braking_decel_g"] = abs(lon)
    return metrics


def _stats(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"mean": None, "median": None, "stddev": None, "min": None, "max": None, "count": 0}
    stddev = (sqrt(sum((x - mean(values)) ** 2 for x in values) / (len(values) - 1))
              if len(values) > 1 else None)
    return {
        "mean": mean(values), "median": median(values), "stddev": stddev,
        "min": min(values), "max": max(values), "count": len(values),
    }


def summarize_response_profiles(
    config_rows: Iterable[Mapping[str, Any]],
    sample_rows: Iterable[Mapping[str, Any]],
    vehicle_mass: float | None = None,
    max_profiles: int = 1500,
) -> dict[str, Any]:
    """Build per-configuration x situation x speed-band response summaries."""
    configs: dict[int, dict[str, Any]] = {}
    for row in config_rows:
        try:
            sliders = row.get("sliders_json") or {}
            if isinstance(sliders, str):
                sliders = json.loads(sliders)
        except (TypeError, ValueError):
            sliders = {}
        if not isinstance(sliders, dict):
            sliders = {}
        try:
            config_id = int(row["id"])
        except (KeyError, TypeError, ValueError):
            continue
        configs[config_id] = {
            "config_id": config_id,
            "config_hash": row.get("config_hash"),
            "build_hash": row.get("build_hash"),
            "profile": row.get("profile"),
            "sliders": sliders,
            "mass_feed": _number(row.get("mass")) if row.get("mass") is not None else vehicle_mass,
        }

    eligible: list[Mapping[str, Any]] = []
    moving_speeds: list[float] = []
    for sample in sample_rows:
        if not _response_eligible(sample):
            continue
        if sample.get("config_id") is None:
            continue
        try:
            if int(sample["config_id"]) not in configs:
                continue
        except (TypeError, ValueError):
            continue
        eligible.append(sample)
        speed = _number(sample.get("speed_kmh"))
        if speed is not None and speed >= 3.5:
            moving_speeds.append(speed)

    max_speed_reference = max(moving_speeds) if moving_speeds else None
    low_edge = max_speed_reference / 3 if max_speed_reference is not None else None
    high_edge = (max_speed_reference * 2 / 3) if max_speed_reference is not None else None

    def band_for(sample: Mapping[str, Any]) -> str:
        speed = _number(sample.get("speed_kmh"))
        if speed is None:
            return "unknown"
        if speed < 3.5 or low_edge is None or high_edge is None:
            return "low"
        if speed <= low_edge:
            return "low"
        if speed <= high_edge:
            return "medium"
        return "high"

    grouped: dict[tuple[int, str, str], dict[str, Any]] = {}
    config_totals: dict[int, int] = defaultdict(int)
    value_totals: dict[str, dict[float, dict[str, Any]]] = defaultdict(dict)
    for sample in eligible:
        config_id = int(sample["config_id"])
        config_totals[config_id] += 1
        cfg = configs[config_id]
        situation = classify_situation(sample)
        speed_band = band_for(sample)
        key = (config_id, situation, speed_band)
        slot = grouped.setdefault(key, {
            "metrics": defaultdict(list), "episodes": set(), "sample_count": 0,
            "first_at": None, "last_at": None,
        })
        slot["sample_count"] += 1
        episode_id = sample.get("episode_id")
        if episode_id is not None:
            slot["episodes"].add(episode_id)
        timestamp = _number(sample.get("received_at"))
        if timestamp is not None:
            slot["first_at"] = timestamp if slot["first_at"] is None else min(slot["first_at"], timestamp)
            slot["last_at"] = timestamp if slot["last_at"] is None else max(slot["last_at"], timestamp)
        for metric, value in _sample_metrics(sample).items():
            slot["metrics"][metric].append(value)
        for param, raw in cfg["sliders"].items():
            values = raw if isinstance(raw, list) else [raw]
            for index, item in enumerate(values):
                number = _number(item)
                if number is None:
                    continue
                param_key = f"{param}.{index}" if isinstance(raw, list) else str(param)
                entry = value_totals[param_key].setdefault(number, {
                    "sample_count": 0, "config_ids": set(),
                })
                entry["sample_count"] += 1
                entry["config_ids"].add(config_id)

    profiles = []
    for (config_id, situation, speed_band), slot in grouped.items():
        cfg = configs[config_id]
        profiles.append({
            **cfg, "situation": situation, "speed_band": speed_band,
            "sample_count": slot["sample_count"],
            "episode_count": len(slot["episodes"]),
            "duration_s": (max(0.0, slot["last_at"] - slot["first_at"])
                           if slot["first_at"] is not None and slot["last_at"] is not None else None),
            "metrics": {name: _stats(values) for name, values in slot["metrics"].items()},
        })
    profiles.sort(key=lambda item: item["sample_count"], reverse=True)

    configuration_summary = []
    for config_id, count in sorted(config_totals.items(), key=lambda item: item[1]):
        cfg = configs[config_id]
        configuration_summary.append({**cfg, "sample_count": count})
    recommendations = []
    for param_key, levels in value_totals.items():
        ordered = sorted(levels.items(), key=lambda item: (item[1]["sample_count"], item[0]))
        for value, info in ordered[:3]:
            candidate_ids = sorted(info["config_ids"], key=lambda cid: config_totals.get(cid, 0))
            if not candidate_ids:
                continue
            candidate_id = candidate_ids[0]
            candidate = configs[candidate_id]
            recommendations.append({
                "parameter": param_key, "value": value,
                "sample_count": info["sample_count"],
                "configuration_count": len(info["config_ids"]),
                "candidate_config": candidate,
                "candidate_sample_count": config_totals.get(candidate_id, 0),
                "reason": "Este valor tiene la menor cobertura registrada entre los niveles observados de este parámetro.",
            })
    recommendations.sort(key=lambda item: (item["sample_count"], item["candidate_sample_count"]))
    return {
        "available": bool(eligible),
        "vehicle_mass_feed": vehicle_mass,
        "eligible_samples": len(eligible),
        "configurations": len(config_totals),
        "profiles_total": len(profiles),
        "profiles": profiles[:max_profiles],
        "profiles_truncated": len(profiles) > max_profiles,
        "configuration_sample_counts": configuration_summary[:100],
        "recommendations": recommendations[:30],
        "speed_bands_kmh": {"low_max": low_edge, "medium_max": high_edge, "reference_max": max_speed_reference},
        "speed_band_method": "Tercios de la máxima velocidad observada en movimiento para este vehículo y paquete/perfil; límites compartidos por todas sus configuraciones consultadas.",
        "limitations": [
            "Los promedios describen telemetría observada; no atribuyen causalidad a un reglaje.",
            "Las muestras de una misma sesión no son pruebas independientes.",
            "Los valores de agarre y suspensión conservan las unidades del feed.",
            "Las recomendaciones indican cobertura baja, no garantizan que una prueba identifique un factor.",
            "Los perfiles se agrupan por configuración, situación y velocidad; no requieren episodios idénticos.",
        ],
    }
