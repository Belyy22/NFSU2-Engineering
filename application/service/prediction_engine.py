"""Conservative, evidence-backed tuning response estimates.

Only matched telemetry from configurations that differ in one numeric slider
is used to estimate that slider's local effect. Multi-slider interactions are
not assumed additive. Predictions outside the observed slider range are refused.
"""
from __future__ import annotations

from collections import defaultdict
from math import isfinite, sqrt
from statistics import median, mean
from typing import Any, Iterable, Mapping

MIN_EPISODE_SAMPLES = 8
MIN_EPISODE_SECONDS = 0.60
EPSILON = 1e-6


def _num(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if isfinite(result) else None


def flatten_numeric(value: Mapping[str, Any], prefix: str = "") -> dict[str, float]:
    output: dict[str, float] = {}
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(item, Mapping):
            output.update(flatten_numeric(item, path))
        elif isinstance(item, (list, tuple)):
            for index, child in enumerate(item):
                number = _num(child)
                if number is not None:
                    output[f"{path}.{index}"] = number
        else:
            number = _num(item)
            if number is not None:
                output[path] = number
    return output


def _avg(values: Iterable[float]) -> float | None:
    items = list(values)
    return mean(items) if items else None


def _std(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    center = mean(values)
    return sqrt(sum((value - center) ** 2 for value in values) / (len(values) - 1))


def _episode_metrics(rows: list[Mapping[str, Any]], activity: str) -> dict[str, float]:
    def values(key: str) -> list[float]:
        return [number for row in rows if (number := _num(row.get(key))) is not None]

    speeds = values("speed_kmh")
    yaw = values("yaw_rate_dps")
    slip = values("slip_angle_deg")
    steer = values("steer_angle_deg")
    lat_g = values("lat_g")
    longitudinal = values("lon_g")
    throttle = values("throttle")
    brake = values("brake")
    output: dict[str, float] = {}

    def put(name: str, series: Iterable[float]) -> None:
        value = _avg(series)
        if value is not None:
            output[name] = value

    put("speed_avg_kmh", speeds)
    if speeds:
        output["speed_peak_kmh"] = max(speeds)
        output["speed_floor_kmh"] = min(speeds)
        if str(activity).startswith("turn-"):
            output["speed_exit_kmh"] = _avg(speeds[max(0, int(len(speeds) * .8)):]) or speeds[-1]
    put("yaw_rate_abs_dps", (abs(v) for v in yaw))
    put("slip_angle_abs_deg", (abs(v) for v in slip))
    put("lateral_g_abs", (abs(v) for v in lat_g))
    yaw_spread = _std(yaw)
    if yaw_spread is not None:
        output["yaw_rate_variability_dps"] = yaw_spread
    put("roll_rate_abs_dps", (abs(v) for v in values("roll_rate_dps")))
    put("pitch_rate_abs_dps", (abs(v) for v in values("pitch_rate_dps")))
    put("front_slip_lat_abs", (abs(v) for v in values("front_slip_lat")))
    put("rear_slip_lat_abs", (abs(v) for v in values("rear_slip_lat")))
    put("front_slip_long_abs", (abs(v) for v in values("front_slip_long")))
    put("rear_slip_long_abs", (abs(v) for v in values("rear_slip_long")))
    put("front_grip_feed", values("front_grip"))
    put("rear_grip_feed", values("rear_grip"))
    put("front_suspension_feed", values("front_susp"))
    put("rear_suspension_feed", values("rear_susp"))
    put("ground_contact_wheels", values("ground_count"))

    response = [
        abs(yaw_value) / abs(steer_value)
        for row in rows
        if (yaw_value := _num(row.get("yaw_rate_dps"))) is not None
        and (steer_value := _num(row.get("steer_angle_deg"))) is not None
        and abs(steer_value) >= 3.0
    ]
    put("yaw_response_dps_per_deg", response)
    bite = [
        abs(g_value) / abs(steer_value)
        for row in rows
        if (g_value := _num(row.get("lat_g"))) is not None
        and (steer_value := _num(row.get("steer_angle_deg"))) is not None
        and abs(steer_value) >= 3.0
    ]
    put("lateral_g_per_steer_deg", bite)

    accel = [
        g_value for row in rows
        if (g_value := _num(row.get("lon_g"))) is not None
        and (_num(row.get("throttle")) or 0) >= .4
        and (_num(row.get("brake")) or 0) < .15 and g_value > 0
    ]
    put("positive_accel_g", accel)
    braking = [
        abs(g_value) for row in rows
        if (g_value := _num(row.get("lon_g"))) is not None
        and (_num(row.get("brake")) or 0) >= .4 and g_value < 0
    ]
    put("braking_decel_g", braking)
    return output


METRIC_META = {
    "speed_avg_kmh": ("Velocidad media", "km/h", "velocidad"),
    "speed_peak_kmh": ("Pico de velocidad del episodio", "km/h", "velocidad"),
    "speed_exit_kmh": ("Velocidad al final del episodio", "km/h", "salida"),
    "positive_accel_g": ("Aceleración longitudinal", "g", "salida"),
    "yaw_rate_abs_dps": ("Velocidad de giro", "°/s", "giro"),
    "yaw_response_dps_per_deg": ("Respuesta de giro por ángulo de dirección", "°/s por °", "giro"),
    "lateral_g_per_steer_deg": ("Mordida lateral por ángulo de dirección", "g por °", "mordida"),
    "lateral_g_abs": ("Aceleración lateral", "g", "mordida"),
    "slip_angle_abs_deg": ("Ángulo de derrape", "°", "derrape"),
    "yaw_rate_variability_dps": ("Variación de guiñada", "°/s", "estabilidad"),
    "front_slip_lat_abs": ("Deslizamiento lateral delantero", "m/s", "tracción"),
    "rear_slip_lat_abs": ("Deslizamiento lateral trasero", "m/s", "tracción"),
    "front_slip_long_abs": ("Deslizamiento longitudinal delantero", "m/s", "tracción"),
    "front_grip_feed": ("Agarre delantero", "feed", "tracción"),
    "rear_grip_feed": ("Agarre trasero", "feed", "tracción"),
    "front_suspension_feed": ("Lectura de suspensión delantera", "feed", "suspensión"),
    "rear_suspension_feed": ("Lectura de suspensión trasera", "feed", "suspensión"),
    "ground_contact_wheels": ("Ruedas en contacto con el suelo", "ruedas", "suspensión"),
    "rear_slip_long_abs": ("Deslizamiento longitudinal trasero", "m/s", "tracción"),
    "roll_rate_abs_dps": ("Velocidad de balanceo", "°/s", "suspensión"),
    "pitch_rate_abs_dps": ("Velocidad de cabeceo", "°/s", "suspensión"),
    "braking_decel_g": ("Desaceleración al frenar", "g", "frenada"),
}


def classify_scope_identity(current_build: str, current_profile: str,
                            candidate_build: str, candidate_profile: str) -> str:
    same_build = str(current_build or "") == str(candidate_build or "")
    same_profile = str(current_profile or "") == str(candidate_profile or "")
    if same_build and same_profile:
        return "paquete y perfil actuales"
    if same_build:
        return "mismo paquete; otro perfil"
    if same_profile:
        return "mismo perfil; otro paquete"
    return "paquete y perfil diferentes"


def summarize_episode_qualification(groups: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """Explain episode qualification without changing the quality filter."""
    candidate_contexts = qualified_contexts = 0
    too_few_samples = too_short_duration = 0
    qualified_ids: set[Any] = set()
    for row in groups:
        candidate_contexts += 1
        count = int(_num(row.get("sample_count")) or 0)
        first_at, last_at = _num(row.get("first_at")), _num(row.get("last_at"))
        duration = max(0.0, (last_at - first_at)) if first_at is not None and last_at is not None else 0.0
        if count < MIN_EPISODE_SAMPLES:
            too_few_samples += 1
            continue
        if duration < MIN_EPISODE_SECONDS:
            too_short_duration += 1
            continue
        qualified_contexts += 1
        if row.get("episode_id") is not None:
            qualified_ids.add(row["episode_id"])
    return {
        "candidate_contexts": candidate_contexts,
        "qualified_contexts": qualified_contexts,
        "qualified_episodes": len(qualified_ids),
        "too_few_samples_contexts": too_few_samples,
        "too_short_duration_contexts": too_short_duration,
    }


def _config_episode_data(samples: Iterable[Mapping[str, Any]]) -> dict:
    """Aggregate qualified episode responses per configuration, not per exact context.

    Activity, surface, input device and map remain recorded as descriptive strata,
    but a configuration comparison does not require the same context to recur.
    Each qualified episode-context segment contributes one metric observation.
    """
    grouped: dict[tuple, list[Mapping[str, Any]]] = defaultdict(list)
    for sample in samples:
        if not sample.get("quality_eligible") or sample.get("episode_id") is None:
            continue
        if sample.get("activity") in ("impact", "airborne/contact", "stopped"):
            continue
        key = (
            sample.get("config_id"), sample.get("episode_id"),
            sample.get("activity") or "unknown", sample.get("surface") or "unknown",
            sample.get("input_device") or "unknown", sample.get("map") or "unknown",
        )
        grouped[key].append(sample)

    result: dict[Any, dict] = {}
    for key, rows in grouped.items():
        times = [_num(row.get("received_at")) for row in rows]
        times = [value for value in times if value is not None]
        duration = max(times) - min(times) if len(times) > 1 else 0.0
        if len(rows) < MIN_EPISODE_SAMPLES or duration < MIN_EPISODE_SECONDS:
            continue
        metrics = _episode_metrics(rows, str(key[2] or "unknown"))
        if not metrics:
            continue
        config_id = key[0]
        slot = result.setdefault(config_id, {
            "episodes": 0, "episode_ids": set(), "contexts": set(),
            "metrics": defaultdict(list),
        })
        slot["episodes"] += 1
        slot["episode_ids"].add(key[1])
        slot["contexts"].add(key[2:])
        for name, value in metrics.items():
            slot["metrics"][name].append(value)

    for slot in result.values():
        # Equal weight per qualified episode-context segment; long sessions do
        # not dominate merely because they emitted more telemetry samples.
        slot["metrics"] = {
            name: mean(values) for name, values in slot["metrics"].items() if values
        }
    return result


def _same_except(left: Mapping[str, float], right: Mapping[str, float], changed_key: str) -> bool:
    keys = set(left) | set(right)
    if changed_key not in keys:
        return False
    for key in keys - {changed_key}:
        a, b = left.get(key), right.get(key)
        if a is None or b is None or abs(a - b) > 1e-5:
            return False
    return True


def _matched_config_pairs(configs: list[dict], outcomes: dict, key: str) -> list[dict]:
    """Pair configs that differ only in one slider, across their own episodes.

    No exact activity/surface/map/device overlap is required. Other slider
    values remain fixed so the parameter contrast is not confounded by another
    recorded slider change.
    """
    pairs = []
    for index, left in enumerate(configs):
        for right in configs[index + 1:]:
            a, b = left["sliders"], right["sliders"]
            if not _same_except(a, b, key):
                continue
            av, bv = a.get(key), b.get(key)
            if av is None or bv is None or abs(bv - av) <= EPSILON:
                continue
            l = outcomes.get(left["id"])
            r = outcomes.get(right["id"])
            if not l or not r:
                continue
            pairs.append({
                "left_id": left["id"], "right_id": right["id"],
                "left_value": av, "right_value": bv,
                "left": l, "right": r,
                "contexts": l["contexts"] | r["contexts"],
            })
    return pairs


def _paired_slopes(matched_pairs: list[dict], metric: str) -> list[dict]:
    pairs = []
    for item in matched_pairs:
        left, right = item["left"], item["right"]
        if metric not in left["metrics"] or metric not in right["metrics"]:
            continue
        pairs.append({
            "left_id": item["left_id"], "right_id": item["right_id"],
            "slope": (right["metrics"][metric] - left["metrics"][metric]) /
                     (item["right_value"] - item["left_value"]),
            "left_value": item["left_value"], "right_value": item["right_value"],
            "left_metric": left["metrics"][metric], "right_metric": right["metrics"][metric],
            "episode_ids": left["episode_ids"] | right["episode_ids"],
            "contexts": item["contexts"],
        })
    return pairs


def _effect_for_key(configs: list[dict], outcomes: dict, baseline: Mapping[str, float],
                    proposal: Mapping[str, float], key: str, metric: str,
                    matched_pairs: list[dict]) -> dict:
    base_value, proposed_value = baseline.get(key), proposal.get(key)
    if base_value is None or proposed_value is None:
        return {"status": "unavailable", "reason": "El parámetro no tiene valores numéricos comparables."}
    delta = proposed_value - base_value
    if abs(delta) <= EPSILON:
        return {"status": "unchanged", "trend": "=", "confidence": "—", "reason": "El parámetro coincide con Default."}

    pairs = _paired_slopes(matched_pairs, metric)
    if not pairs:
        return {"status": "unavailable", "reason": "No hay configuraciones del mismo vehículo y paquete que aíslen este parámetro manteniendo los demás sliders constantes."}

    observed_values = [value for item in pairs for value in (item["left_value"], item["right_value"])]
    low, high = min(observed_values), max(observed_values)
    if proposed_value < low - EPSILON or proposed_value > high + EPSILON or base_value < low - EPSILON or base_value > high + EPSILON:
        return {"status": "out_of_range", "reason": f"Fuera del rango observado ({low:.3f} a {high:.3f}); no se extrapola."}

    slopes = [item["slope"] for item in pairs]
    slope = median(slopes)
    unique_pairs = {(min(item["left_id"], item["right_id"]), max(item["left_id"], item["right_id"])) for item in pairs}
    pair_count = len(unique_pairs)
    unique_config_ids = {config_id for pair in unique_pairs for config_id in pair}
    raw_delta = slope * delta
    direction_share = sum(1 for value in slopes if value * delta > 0) / len(slopes)
    slope_spread = median([abs(value - slope) for value in slopes])
    relative_spread = slope_spread / max(abs(slope), EPSILON)
    episode_count = len({episode_id for item in pairs for episode_id in item["episode_ids"]})
    levels = len({round(value, 5) for item in pairs for value in (item["left_value"], item["right_value"])})
    baseline_metrics = []
    for item in pairs:
        nearest = item["left_metric"] if abs(item["left_value"] - base_value) <= abs(item["right_value"] - base_value) else item["right_metric"]
        baseline_metrics.append(nearest)
    baseline_metric = median(baseline_metrics)
    no_change_tolerance = max(abs(baseline_metric) * .002, .001)
    if pair_count >= 2 and max(abs(value * delta) for value in slopes) <= no_change_tolerance:
        return {
            "status": "unchanged", "trend": "=",
            "delta": 0.0, "percent": 0.0, "baseline_value": baseline_metric,
            "confidence": "media" if pair_count >= 3 else "baja",
            "pair_count": pair_count, "independent_episode_count": episode_count,
            "observed_levels": levels, "context_count": len({context for item in pairs for context in item["contexts"]}),
            "reason": "No se detecta una variación relevante dentro de la resolución de las mediciones.",
        }
    if direction_share >= .8 and pair_count >= 3 and levels >= 3 and relative_spread <= .5:
        confidence = "alta" if pair_count >= 5 and len(unique_config_ids) >= 4 and levels >= 4 and relative_spread <= .25 else "media"
        status = "quantified"
    elif direction_share >= .65 and pair_count >= 1:
        confidence = "baja"
        status = "trend"
    else:
        return {"status": "inconsistent", "reason": "Las comparaciones entre configuraciones no muestran una dirección consistente."}

    percent = (raw_delta / abs(baseline_metric) * 100) if abs(baseline_metric) > EPSILON else None
    return {
        "status": status, "trend": "+" if raw_delta > 0 else "-" if raw_delta < 0 else "=",
        "delta": raw_delta if status == "quantified" else None,
        "percent": percent if status == "quantified" else None,
        "baseline_value": baseline_metric, "confidence": confidence,
        "pair_count": pair_count, "independent_episode_count": episode_count,
        "observed_levels": levels, "context_count": len({context for item in pairs for context in item["contexts"]}),
        "activities": sorted({str(context[0]) for item in pairs for context in item["contexts"]}),
        "direction_consistency": direction_share,
        "relative_slope_spread": relative_spread,
        "reason": "Estimación basada en comparaciones históricas emparejadas; no equivale a una prueba causal controlada.",
    }



OBSERVED_METRICS = (
    ("speed_avg_kmh", "Velocidad media", "km/h"),
    ("positive_accel_g", "Aceleración longitudinal", "g"),
    ("yaw_rate_abs_dps", "Velocidad de giro", "°/s"),
    ("yaw_response_dps_per_deg", "Respuesta de giro por ángulo de dirección", "°/s por °"),
    ("lateral_g_per_steer_deg", "Mordida lateral por ángulo de dirección", "g por °"),
    ("lateral_g_abs", "Aceleración lateral", "g"),
    ("slip_angle_abs_deg", "Ángulo de derrape", "°"),
    ("front_slip_lat_abs", "Deslizamiento lateral delantero", "m/s"),
    ("rear_slip_lat_abs", "Deslizamiento lateral trasero", "m/s"),
    ("front_grip_feed", "Agarre delantero", "feed"),
    ("rear_grip_feed", "Agarre trasero", "feed"),
    ("roll_rate_abs_dps", "Velocidad de balanceo", "°/s"),
    ("pitch_rate_abs_dps", "Velocidad de cabeceo", "°/s"),
    ("braking_decel_g", "Desaceleración al frenar", "g"),
)


def summarize_observed_behavior(config_rows: Iterable[Mapping[str, Any]],
                                sample_rows: Iterable[Mapping[str, Any]],
                                preferred_build_hash: str | None = None,
                                preferred_profile: str | None = None) -> dict[str, Any]:
    """Describe the dominant recorded setup for one vehicle without mixing setups.

    This is descriptive telemetry, not an estimate of what a slider change causes.
    Episodes are averaged equally so long sessions do not dominate the result.
    """
    import json
    configs = {}
    for row in config_rows:
        try:
            raw = row.get("sliders_json") or "{}"
            sliders = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            sliders = {}
        configs[row["id"]] = {
            "build_hash": row.get("build_hash"),
            "profile": row.get("profile"),
            "config_hash": row.get("config_hash"),
            "sliders": sliders if isinstance(sliders, dict) else {},
        }

    episodes: dict[tuple, list[Mapping[str, Any]]] = defaultdict(list)
    total_eligible = 0
    for sample in sample_rows:
        if not sample.get("quality_eligible") or sample.get("episode_id") is None:
            continue
        if sample.get("activity") in ("impact", "airborne/contact", "stopped"):
            continue
        config_id = sample.get("config_id")
        if config_id not in configs:
            continue
        total_eligible += 1
        key = (config_id, sample.get("episode_id"), sample.get("activity") or "unknown",
               sample.get("surface") or "unknown", sample.get("input_device") or "unknown",
               sample.get("map") or "unknown")
        episodes[key].append(sample)

    groups: dict[tuple, dict[str, Any]] = {}
    for key, rows in episodes.items():
        times = [_num(row.get("received_at")) for row in rows]
        times = [value for value in times if value is not None]
        if len(rows) < MIN_EPISODE_SAMPLES or len(times) < 2 or max(times) - min(times) < MIN_EPISODE_SECONDS:
            continue
        config = configs[key[0]]
        group_key = (config["build_hash"], config["profile"], config["config_hash"])
        slot = groups.setdefault(group_key, {
            "build_hash": config["build_hash"], "profile": config["profile"],
            "config_hash": config["config_hash"], "sliders": config["sliders"],
            "episode_count": 0, "sample_count": 0, "contexts": set(),
            "metric_values": defaultdict(list),
        })
        metrics = _episode_metrics(rows, str(key[2]))
        if not metrics:
            continue
        slot["episode_count"] += 1
        slot["sample_count"] += len(rows)
        slot["contexts"].add(key[2:])
        for name, value in metrics.items():
            slot["metric_values"][name].append(value)

    if not groups:
        return {
            "available": False, "eligible_samples": total_eligible,
            "qualified_episodes": 0, "configurations": 0,
            "note": "No hay episodios históricos suficientemente completos para describir el comportamiento.",
        }

    ordered = sorted(groups.values(), key=lambda item: (
        item["episode_count"], item["sample_count"],
        item["build_hash"] == preferred_build_hash and item["profile"] == preferred_profile,
    ), reverse=True)
    selected = ordered[0]
    metrics = []
    for key, label, unit in OBSERVED_METRICS:
        values = selected["metric_values"].get(key) or []
        metrics.append({
            "metric": key, "label": label, "unit": unit,
            "value": mean(values) if values else None,
            "episode_count": len(values),
        })
    return {
        "available": True,
        "build_hash": selected["build_hash"],
        "profile": selected["profile"],
        "config_hash": selected["config_hash"],
        "sliders": selected["sliders"],
        "sample_count": selected["sample_count"],
        "eligible_samples": total_eligible,
        "episode_count": selected["episode_count"],
        "context_count": len(selected["contexts"]),
        "configurations": len(groups),
        "metrics": metrics,
        "note": "Promedios descriptivos de episodios observados en una sola configuración. No predicen el efecto causal de cambiar un reglaje.",
    }

def predict_effects(config_rows: Iterable[Mapping[str, Any]],
                    sample_rows: Iterable[Mapping[str, Any]],
                    baseline_sliders: Mapping[str, Any],
                    proposal_sliders: Mapping[str, Any]) -> dict[str, Any]:
    """Estimate main effects from matched one-slider historical comparisons."""
    baseline = flatten_numeric(baseline_sliders)
    proposal = flatten_numeric(proposal_sliders)
    changed = sorted(
        key for key in set(baseline) | set(proposal)
        if key in baseline and key in proposal and abs(baseline[key] - proposal[key]) > EPSILON
    )
    configs = []
    for row in config_rows:
        try:
            sliders_raw = row.get("sliders_json") or "{}"
            import json
            sliders = json.loads(sliders_raw) if isinstance(sliders_raw, str) else sliders_raw
        except (TypeError, ValueError):
            sliders = {}
        if isinstance(sliders, dict):
            configs.append({"id": row["id"], "sliders": flatten_numeric(sliders)})

    outcomes = _config_episode_data(sample_rows)
    matched_pairs = {key: _matched_config_pairs(configs, outcomes, key) for key in changed}
    effects = []
    for metric, (label, unit, category) in METRIC_META.items():
        by_parameter = []
        for key in changed:
            result = _effect_for_key(configs, outcomes, baseline, proposal, key, metric, matched_pairs[key])
            by_parameter.append({"parameter": key, **result})
        if by_parameter:
            effects.append({"metric": metric, "label": label, "unit": unit, "category": category,
                            "contributions": by_parameter,
                            "combined_status": "not_estimated" if len(changed) > 1 else by_parameter[0]["status"]})
        else:
            effects.append({"metric": metric, "label": label, "unit": unit, "category": category,
                            "contributions": [], "combined_status": "unavailable"})

    if not changed:
        effects = [
            {"metric": metric, "label": label, "unit": unit, "category": category,
             "contributions": [{"status": "unchanged", "trend": "=", "confidence": "—",
                                "reason": "La propuesta coincide con Default."}],
             "combined_status": "unchanged"}
            for metric, (label, unit, category) in METRIC_META.items()
        ]
    qualified_configurations = len(outcomes)
    qualified_contexts = sum(len(slot["contexts"]) for slot in outcomes.values())
    qualified_episodes = len({episode_id for slot in outcomes.values() for episode_id in slot["episode_ids"]})
    matched_config_pairs = {
        (min(pair["left_id"], pair["right_id"]), max(pair["left_id"], pair["right_id"]))
        for pairs in matched_pairs.values() for pair in pairs
    }
    matched_pair_count = len(matched_config_pairs)
    if not changed:
        note = "La propuesta coincide con Default; no hay ningún cambio de reglaje que estimar."
    elif not sample_rows:
        note = "No hay muestras elegibles para entrenar comparaciones en este paquete y perfil."
    elif not outcomes:
        note = "Hay telemetría, pero no episodios que cumplan los mínimos de duración y muestras. Las muestras aisladas no bastan para atribuir cambios a un reglaje."
    elif matched_pair_count == 0:
        note = ("Hay telemetría y episodios aptos, pero no existen configuraciones del mismo vehículo y paquete que permitan aislar el slider modificado. "
                "No se exige repetir la misma actividad, superficie, mapa o dispositivo: se agregan episodios independientes por configuración. "
                "Para atribuir una diferencia a un slider, los demás parámetros registrados deben permanecer constantes entre las configuraciones comparadas.")
    elif len(changed) > 1:
        note = "Hay comparaciones históricas individuales, pero el efecto conjunto de varios sliders no se suma: todavía falta validar un modelo multivariable."
    else:
        note = "Estimación empírica local basada en configuraciones y episodios comparables. No equivale a una prueba causal controlada."
    return {
        "available": True, "changed_parameters": changed, "effects": effects,
        "qualified_configurations": qualified_configurations,
        "qualified_contexts": qualified_contexts,
        "qualified_episodes": qualified_episodes,
        "matched_pair_count": matched_pair_count,
        "note": note,
    }
