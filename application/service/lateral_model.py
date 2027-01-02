"""Fast pre-drive lateral response estimator.

The Mustang-derived coefficients remain unchanged. Pre-drive proxy terms are
kept separate from the live empirical regression because they are not
dimensionally identical to the measured yaw/slip-lateral inputs.
"""
from __future__ import annotations
from math import isfinite
from statistics import mean
from typing import Any, Mapping

BASE_COEFFICIENTS = {"b0": 0.02652, "b1": -0.00013, "b2": 0.05078, "b3": 0.15165, "b4": 0.01299}
REF_MASS_KG = 1560.0
MASS_COEFF_BASELINE = 0.0
MASS_COEFF_EXPERIMENTAL = 0.08
BANDS_KMH = (("baja", 60.0), ("media", 120.0), ("alta", 200.0))
DRIVETRAIN_PROFILES = {
    "RWD": {"yawScale": 1.00, "balScale": 1.00, "slipGainScale": 1.00, "steerSlipBoost": 0.000, "sustainScale": 1.00},
    "FWD": {"yawScale": 0.90, "balScale": 0.55, "slipGainScale": 0.92, "steerSlipBoost": 0.015, "sustainScale": 0.80},
    "AWD": {"yawScale": 0.95, "balScale": 0.72, "slipGainScale": 0.88, "steerSlipBoost": 0.005, "sustainScale": 0.65},
}

def _number(value: Any) -> float | None:
    try: result = float(value)
    except (TypeError, ValueError): return None
    return result if isfinite(result) else None

def _drivetrain(info: Mapping[str, Any], live: Mapping[str, Any]) -> tuple[str, str]:
    explicit = str(info.get("drivetrain") or "").upper()
    if explicit in DRIVETRAIN_PROFILES: return explicit, "car-info.drivetrain"
    rear_share = _number(info.get("rearShare"))
    if rear_share is not None:
        if rear_share < 0.2: return "FWD", "car-info.rearShare"
        if rear_share >= 0.8: return "RWD", "car-info.rearShare"
        return "AWD", "car-info.rearShare"
    split = _number(live.get("driveSplit"))
    if split is not None:
        if split < 0.2: return "FWD", "car.driveSplit"
        if split >= 0.8: return "RWD", "car.driveSplit"
        return "AWD", "car.driveSplit"
    return "RWD", "fallback-RWD"

def _slider_values(sliders: Mapping[str, Any]) -> dict[str, float]:
    kf = mean((_number(sliders.get("frontSprings")) or 0.0, _number(sliders.get("frontShocks")) or 0.0, _number(sliders.get("frontSwayBar")) or 0.0))
    kr = mean((_number(sliders.get("rearSprings")) or 0.0, _number(sliders.get("rearShocks")) or 0.0, _number(sliders.get("rearSwayBar")) or 0.0))
    return {
        "kF": kf, "kR": kr, "dK": kf - kr,
        "dAero": (_number(sliders.get("rearDownforce")) or 0.0) - (_number(sliders.get("frontDownforce")) or 0.0),
        "dGrip": (_number(sliders.get("rearTireGrip")) or 0.0) - (_number(sliders.get("frontTireGrip")) or 0.0),
        "dDamper": (_number(sliders.get("rearShocks")) or 0.0) - (_number(sliders.get("frontShocks")) or 0.0),
    }


SLIDER_BYTE_PARAMS = (
    ("frontSprings", "Muelles delanteros", 0),
    ("frontShocks", "Amortiguadores delanteros", 1),
    ("frontSwayBar", "Barra estabilizadora delantera", 2),
    ("frontLowering", "Altura delantera", 3),
    ("rearSprings", "Muelles traseros", 4),
    ("rearShocks", "Amortiguadores traseros", 5),
    ("rearSwayBar", "Barra estabilizadora trasera", 6),
    ("rearLowering", "Altura trasera", 7),
    ("steeringRatio", "Dirección", 8),
    ("nosDuration", "Duración de nitro", 16),
    ("nosTorque", "Flujo/potencia de nitro", 17),
    ("brakeBias", "Balance de freno", 18),
    ("frontTireGrip", "Agarre delantero", 19),
    ("rearTireGrip", "Agarre trasero", 20),
    ("frontDownforce", "Carga aerodinámica delantera", 21),
    ("rearDownforce", "Carga aerodinámica trasera", 22),
)

def encode_normalized_sliders(sliders: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Map normalized [-1, 1] menu values to the game's provisional 0..200 setup byte.

    The byte encoding is documented by reverse-engineered NFSU2 modding work.
    It does NOT apply per-car/installed-part tuning-record bounds from GLOBALB.BUN.
    """
    rows = []
    for key, label, param in SLIDER_BYTE_PARAMS:
        value = _number(sliders.get(key))
        if value is None:
            continue
        clamped = max(-1.0, min(1.0, value))
        byte = max(0, min(200, int((100.0 + clamped * 100.0) + 0.5)))
        encoded = (byte - 100) / 100.0
        rows.append({
            "key": key, "label": label, "param": param,
            "requested_normalized": value, "clamped_normalized": clamped,
            "setup_byte": byte, "encoded_normalized": encoded,
            "quantization_error": encoded - value,
            "part_range_status": "unknown_without_GLOBALB_BUN",
        })
    return rows

\ndef predict_lateral_behavior(sliders: Mapping[str, Any], car_info: Mapping[str, Any] | None = None,
                             live_car: Mapping[str, Any] | None = None, *, ref_mass_kg: float = REF_MASS_KG,
                             mass_coeff: float = MASS_COEFF_BASELINE, steer_pct: float = 100.0) -> dict[str, Any]:
    """Estimate pre-drive lateral response; proxies are not live measured signals."""
    info = car_info if isinstance(car_info, Mapping) else {}
    live = live_car if isinstance(live_car, Mapping) else {}
    mass = _number(info.get("mass"))
    mass_source = "car-info.mass"
    if mass is None or mass <= 0:
        mass, mass_source = ref_mass_kg, "fallback-refMassKg"
    bop = live.get("bop") if isinstance(live.get("bop"), Mapping) else {}
    bop_mass = _number(bop.get("mass"))
    if bop_mass is not None and bop_mass > 0:
        mass *= bop_mass
        mass_source += " × car.bop.mass"
    reference = _number(ref_mass_kg) or REF_MASS_KG
    mass_ratio = mass / reference
    mass_delta = mass_ratio - 1.0
    mass_factor = _number(mass_coeff)
    if mass_factor is None: mass_factor = MASS_COEFF_BASELINE
    drivetrain, drivetrain_source = _drivetrain(info, live)
    profile = DRIVETRAIN_PROFILES[drivetrain]
    split = _number(live.get("driveSplit"))
    values = _slider_values(sliders or {})
    steer_norm = max(0.0, min(1.0, (_number(steer_pct) if _number(steer_pct) is not None else 100.0) / 100.0))
    awd_bias = (split - 0.5) * 0.4 if drivetrain == "AWD" and split is not None else 0.0
    bands = []
    for band, speed in BANDS_KMH:
        speed_factor = max(0.35, min(1.25, speed / 120.0))
        yaw_gain = max(0.22, (0.78 - 0.45*values["dK"] - 0.25*values["dAero"] - 0.14*mass_delta) * profile["yawScale"])
        pred_yaw = max(0.02, steer_norm * yaw_gain * speed_factor)
        pred_bal = (2.8*values["dK"] - 1.6*values["dAero"] - 2.2*values["dGrip"] - 0.9*mass_delta + awd_bias) * profile["balScale"]
        base_slip = max(0.0, BASE_COEFFICIENTS["b0"] + BASE_COEFFICIENTS["b1"]*speed
                        + BASE_COEFFICIENTS["b2"]*steer_norm + BASE_COEFFICIENTS["b3"]*pred_yaw
)
        pred_slip = max(0.0, (base_slip*profile["slipGainScale"] + steer_norm*profile["steerSlipBoost"])
                        * (1.0 + mass_factor*mass_delta))
        sustain_bias = (-0.14*values["dK"] + 0.08*values["dGrip"] + 0.06*values["dDamper"] + 0.10*mass_delta) * profile["sustainScale"]
        slip_end = pred_slip * max(0.5, 1.0 + sustain_bias*(0.5 + 0.5*steer_norm))
        trend_pct = ((slip_end - pred_slip) / max(0.02, pred_slip))*100.0
        bands.append({"band":band,"speed_kmh":speed,"pred_slip_model_units":pred_slip,"pred_yaw_proxy":pred_yaw,
                      "pred_balance_proxy":pred_bal,"slip_end_estimate_model_units":slip_end,"trend_pct":trend_pct,
                      "trend":"up" if trend_pct>1 else "down" if trend_pct< -1 else "flat"})
    return {
        "model":"slip-predictor-pre-drive-v1","available":True,
        "vehicle_adaptation":{"mass_kg":mass,"reference_mass_kg":reference,"mass_ratio":mass_ratio,
            "mass_delta":mass_delta,"mass_source":mass_source,"mass_coeff":mass_factor,
            "drivetrain":drivetrain,"drivetrain_source":drivetrain_source,"drive_split":split,
            "drivetrain_profile":dict(profile)},
        "suspension_balance":values,"steer_pct":steer_norm*100.0,"bands":bands,\n        "slider_mapping":encode_normalized_sliders(sliders or {}),\n        "signal_units":{"pred_yaw_proxy":"rad/s aproximados (heurístico)","wheel_slip_lat":"m/s (feed)","pred_slip_model_units":"unidad de salida aún no confirmada"},
        "limitations":["Estimación previa al giro; no es una medición ni garantía.",
            "Los coeficientes base proceden del Mustang GT.",
            "Los perfiles FWD/AWD y massCoeff=0.08 son heurísticos experimentales.",
            "predYaw es un proxy de menú/dyno; predBal se informa por separado y no sustituye el término b4 medido slipLat_R-slipLat_F.",
            "No incorpora pendiente, salto, superficie ni correcciones del conductor.",\n            "La codificación base de setup usa bytes 0..200 y pasos normalizados de 0.01; los límites efectivos por vehículo/piezas siguen sin conocerse sin GLOBALB.BUN."]
    }
