"""Evidence-preserving analysis primitives for NFSU2 Engineering.

This module deliberately does not decide whether a vehicle is stable. It
summarizes the vehicle response to observed control combinations, including
high-slip and high-yaw behavior. It does not produce tuning predictions or a
prediction-confidence score.
"""
from __future__ import annotations

from collections import defaultdict
from math import isfinite
from statistics import mean
from typing import Any, Iterable, Mapping


CONTROL_THRESHOLD = 0.15
STEER_THRESHOLD = 0.08


def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if isfinite(result) else None


def _mean(values: Iterable[float]) -> float | None:
    items = list(values)
    return mean(items) if items else None


def speed_partition(speed_kmh: Any, max_speed_reference_kmh: Any,
                    micro_fraction: float = 1 / 20) -> dict[str, Any] | None:
    """Return broad and fine speed bands relative to a vehicle reference.

    Broad bands divide the reference maximum into thirds. Fine bins default
    to 1/20 of the reference (5%); they are not fixed km/h bins and therefore
    scale with the vehicle. Speeds above the reference are retained and marked.
    """
    speed = _number(speed_kmh)
    reference = _number(max_speed_reference_kmh)
    fraction = _number(micro_fraction)
    if speed is None or reference is None or reference <= 0:
        return None
    if fraction is None or fraction <= 0 or fraction > 1:
        raise ValueError("micro_fraction must be greater than 0 and at most 1")

    ratio = max(0.0, speed) / reference
    broad_index = min(2, int(ratio * 3))
    broad = ("low", "medium", "high")[broad_index]
    bin_width = reference * fraction
    index = int(max(0.0, speed) // bin_width)
    lower = index * bin_width
    upper = lower + bin_width
    return {
        "reference_max_kmh": reference,
        "broad_band": broad,
        "micro_index": index,
        "micro_min_kmh": round(lower, 3),
        "micro_max_kmh": round(upper, 3),
        "above_reference": speed > reference,
        "partition_fraction": fraction,
    }


def control_signature(sample: Mapping[str, Any]) -> str:
    """Describe simultaneous driver commands without judging their outcome."""
    steer = _number(sample.get("steer")) or 0.0
    throttle = _number(sample.get("throttle")) or 0.0
    brake = _number(sample.get("brake")) or 0.0
    handbrake = _number(sample.get("handbrake")) or 0.0
    clutch = _number(sample.get("clutch")) or 0.0

    controls = []
    if abs(steer) >= STEER_THRESHOLD:
        controls.append("steer-left" if steer < 0 else "steer-right")
    if throttle >= CONTROL_THRESHOLD:
        controls.append("throttle")
    if brake >= CONTROL_THRESHOLD:
        controls.append("brake")
    if handbrake >= CONTROL_THRESHOLD:
        controls.append("handbrake")
    if clutch >= CONTROL_THRESHOLD:
        controls.append("clutch")
    return "+".join(controls) if controls else "coast-or-neutral"


def _absolute_mean(rows: list[Mapping[str, Any]], key: str) -> float | None:
    return _mean(abs(v) for row in rows if (v := _number(row.get(key))) is not None)


def summarize_interactions(samples: Iterable[Mapping[str, Any]],
                           max_speed_reference_kmh: float,
                           micro_fraction: float = 1 / 20) -> dict[str, Any]:
    """Aggregate observed responses by speed and combined control signature.

    Episode IDs, not individual frames, are the independent evidence units.
    Samples without an episode ID remain visible but do not count as an
    independent episode. No stability/slip/yaw threshold excludes a sample.
    """
    groups: dict[tuple[Any, ...], list[Mapping[str, Any]]] = defaultdict(list)
    captured = 0
    missing_speed = 0

    for sample in samples:
        captured += 1
        partition = speed_partition(
            sample.get("speed_kmh"), max_speed_reference_kmh, micro_fraction
        )
        if partition is None:
            missing_speed += 1
            continue
        signature = control_signature(sample)
        key = (
            partition["broad_band"], partition["micro_index"], signature,
            sample.get("surface") or "unknown",
            sample.get("input_device") or "unknown",
            sample.get("config_hash") or "unknown",
        )
        groups[key].append(sample)

    results = []
    for key, rows in sorted(groups.items(), key=lambda item: (item[0][0], item[0][1], item[0][2:])):
        broad, micro_index, signature, surface, input_device, config_hash = key
        speeds = [v for row in rows if (v := _number(row.get("speed_kmh"))) is not None]
        episodes = {row.get("episode_id") for row in rows if row.get("episode_id") is not None}
        results.append({
            "speed_band": broad,
            "micro_index": micro_index,
            "micro_min_kmh": round(micro_index * max_speed_reference_kmh * micro_fraction, 3),
            "micro_max_kmh": round((micro_index + 1) * max_speed_reference_kmh * micro_fraction, 3),
            "control_signature": signature,
            "surface": surface,
            "input_device": input_device,
            "config_hash": config_hash,
            "sample_count": len(rows),
            "independent_episode_count": len(episodes),
            "avg_speed_kmh": _mean(speeds),
            "min_speed_kmh": min(speeds) if speeds else None,
            "max_speed_kmh": max(speeds) if speeds else None,
            "below_3_5_kmh_sample_count": sum(1 for value in speeds if value < 3.5),
            "below_3_5_kmh_fraction": (
                sum(1 for value in speeds if value < 3.5) / len(speeds) if speeds else None
            ),
            "avg_abs_yaw_rate_dps": _absolute_mean(rows, "yaw_rate_dps"),
            "avg_abs_slip_angle_deg": _absolute_mean(rows, "slip_angle_deg"),
            "avg_abs_steer_command": _absolute_mean(rows, "steer"),
            "avg_abs_steer_angle_deg": _absolute_mean(rows, "steer_angle_deg"),
            "avg_abs_lat_g": _absolute_mean(rows, "lat_g"),
            "avg_abs_front_slip_lat": _absolute_mean(rows, "front_slip_lat"),
            "avg_abs_rear_slip_lat": _absolute_mean(rows, "rear_slip_lat"),
            "avg_throttle": _mean(v for row in rows if (v := _number(row.get("throttle"))) is not None),
            "avg_brake": _mean(v for row in rows if (v := _number(row.get("brake"))) is not None),
            "avg_handbrake": _mean(v for row in rows if (v := _number(row.get("handbrake"))) is not None),
            "avg_clutch": _mean(v for row in rows if (v := _number(row.get("clutch"))) is not None),
            "contains_high_slip_or_yaw": any(
                (abs(_number(row.get("slip_angle_deg")) or 0) >= 30)
                or (abs(_number(row.get("yaw_rate_dps")) or 0) >= 90)
                for row in rows
            ),
        })

    return {
        "method": "observed control combinations grouped by relative speed micro-band, surface and input device",
        "max_speed_reference_kmh": float(max_speed_reference_kmh),
        "micro_fraction": micro_fraction,
        "captured_sample_count": captured,
        "analyzed_sample_count": captured - missing_speed,
        "missing_speed_sample_count": missing_speed,
        "group_count": len(results),
        "groups": results,
        "limitations": [
            "These are observational summaries, not causal effects of a tuning parameter.",
            "Frames are not independent tests; independent_episode_count counts distinct episode IDs only.",
            "Steer command and physical steer angle are reported separately.",
            "High slip and yaw are retained and described, not rejected as unstable.",
            "Prediction confidence is intentionally not calculated by this module.",
        ],
    }


def classify_temporal_window(duration_s: Any) -> dict[str, Any]:
    """Classify a measured response window without imposing a sample-count gate.

    The 10-second boundary is a descriptive analysis tier, not a claim that
    every maneuver ends at that time. Short fragments remain valid observations.
    """
    duration = _number(duration_s)
    if duration is None or duration < 0:
        return {"layer": "unknown", "label": "Duración no disponible"}
    if duration <= 10.0:
        return {"layer": "instantaneous", "label": "Respuesta corta · 0–10 s"}
    return {"layer": "prolonged", "label": "Comportamiento prolongado · >10 s"}


def segment_interaction_windows(samples: Iterable[Mapping[str, Any]],
                                max_speed_reference_kmh: float,
                                micro_fraction: float = 1 / 20,
                                max_gap_seconds: float = 0.35) -> list[dict[str, Any]]:
    """Build temporal windows for an episode, tracking changing controls and speed.

    Micro-speed bins and control signatures are attributes, not split criteria.
    Episode/context changes and real timestamp gaps end a window. Short fragments
    remain visible and are explicitly marked rather than silently discarded.
    """
    ordered = sorted(
        (sample for sample in samples if isinstance(sample, Mapping)),
        key=lambda sample: (
            _number(sample.get("received_at"))
            if _number(sample.get("received_at")) is not None else float("inf")
        ),
    )
    windows: list[list[Mapping[str, Any]]] = []
    current: list[Mapping[str, Any]] = []
    current_key: tuple[Any, ...] | None = None
    previous_at: float | None = None

    for sample in ordered:
        partition = speed_partition(sample.get("speed_kmh"), max_speed_reference_kmh, micro_fraction)
        if partition is None:
            if current:
                windows.append(current)
                current = []
            current_key = None
            previous_at = None
            continue
        timestamp = _number(sample.get("received_at"))
        key = (
            sample.get("episode_id"), sample.get("surface") or "unknown",
            sample.get("input_device") or "unknown", sample.get("config_hash") or "unknown",
            sample.get("build_hash") or "unknown", sample.get("profile") or "unknown",
        )
        gap = timestamp - previous_at if timestamp is not None and previous_at is not None else 0.0
        if current and (key != current_key or gap < 0 or gap > max_gap_seconds):
            windows.append(current)
            current = []
        current.append(sample)
        current_key = key
        previous_at = timestamp

    if current:
        windows.append(current)

    output = []
    for rows in windows:
        first, last = rows[0], rows[-1]
        times = [_number(row.get("received_at")) for row in rows]
        valid_times = [value for value in times if value is not None]
        duration = max(0.0, valid_times[-1] - valid_times[0]) if len(valid_times) > 1 else 0.0
        slips = [_number(row.get("slip_angle_deg")) for row in rows]
        slips = [value for value in slips if value is not None]
        steer_values = [_number(row.get("steer")) for row in rows]
        steer_values = [value for value in steer_values if value is not None]
        signatures = [control_signature(row) for row in rows]
        signature_sequence = []
        for signature in signatures:
            if not signature_sequence or signature != signature_sequence[-1]:
                signature_sequence.append(signature)
        reversals = sum(
            1 for left, right in zip(steer_values, steer_values[1:])
            if abs(left) >= STEER_THRESHOLD and abs(right) >= STEER_THRESHOLD and left * right < 0
        )
        start_speed, end_speed = _number(first.get("speed_kmh")), _number(last.get("speed_kmh"))
        start_partition = speed_partition(start_speed, max_speed_reference_kmh, micro_fraction)
        end_partition = speed_partition(end_speed, max_speed_reference_kmh, micro_fraction)
        start_signature = signatures[0] if signatures else "unknown"
        end_signature = signatures[-1] if signatures else "unknown"
        temporal_layer = classify_temporal_window(duration)
        output.append({
            "episode_id": first.get("episode_id"), "sample_count": len(rows),
            "duration_s": duration, "analysis_layer": temporal_layer["layer"],
            "analysis_layer_label": temporal_layer["label"],
            "analysis_threshold_seconds": 10.0,
            "is_fragment": len(rows) < 3 or duration < 0.15,
            "start_at": valid_times[0] if valid_times else None,
            "end_at": valid_times[-1] if valid_times else None,
            "speed_band_start": start_partition["broad_band"] if start_partition else None,
            "speed_band_end": end_partition["broad_band"] if end_partition else None,
            "micro_index_start": start_partition["micro_index"] if start_partition else None,
            "micro_index_end": end_partition["micro_index"] if end_partition else None,
            "control_signature": start_signature if len(signature_sequence) == 1 else "cambio de controles",
            "control_signature_start": start_signature, "control_signature_end": end_signature,
            "control_signature_sequence": signature_sequence,
            "control_signature_changes": max(0, len(signature_sequence) - 1),
            "config_hash": first.get("config_hash"), "build_hash": first.get("build_hash"),
            "profile": first.get("profile"), "surface": first.get("surface") or "unknown",
            "input_device": first.get("input_device") or "unknown",
            "steering_start_direction": (
                "left" if (_number(first.get("steer")) or 0) < -STEER_THRESHOLD
                else "right" if (_number(first.get("steer")) or 0) > STEER_THRESHOLD else "neutral"
            ),
            "steering_end_direction": (
                "left" if (_number(last.get("steer")) or 0) < -STEER_THRESHOLD
                else "right" if (_number(last.get("steer")) or 0) > STEER_THRESHOLD else "neutral"
            ),
            "start_speed_kmh": start_speed, "end_speed_kmh": end_speed,
            "speed_delta_kmh": end_speed - start_speed if start_speed is not None and end_speed is not None else None,
            "avg_abs_yaw_rate_dps": _absolute_mean(rows, "yaw_rate_dps"),
            "avg_abs_slip_angle_deg": _absolute_mean(rows, "slip_angle_deg"),
            "slip_start_deg": slips[0] if slips else None,
            "slip_end_deg": slips[-1] if slips else None,
            "slip_delta_deg": slips[-1] - slips[0] if len(slips) >= 2 else None,
            "steering_direction_reversals": reversals,
            "high_slip_or_yaw_observed": any(
                abs(_number(row.get("slip_angle_deg")) or 0) >= 30
                or abs(_number(row.get("yaw_rate_dps")) or 0) >= 90 for row in rows
            ),
        })
    return output
