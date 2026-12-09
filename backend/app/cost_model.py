"""Loads the trained cost model once and turns validated inputs into an estimate.

The model predicts COST PER SQ FT. The total is that times the area.
Files expected in backend/model/: cost_model.joblib and metrics.json
(both are created by running train_model.py).
"""
from __future__ import annotations

import json
import logging
import math
from pathlib import Path

import joblib
import pandas as pd

log = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).resolve().parent.parent / "model"
MODEL_PATH = MODEL_DIR / "cost_model.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"

LOCATIONS = ("Urban", "Rural")
QUALITIES = ("Basic", "Standard", "Premium")
CONSTRUCTION_TYPES = ("Residential", "Commercial", "Industrial")

# Cost breakdown shares (% of total). These are ASSUMPTIONS, not learned by the model.
COST_BREAKDOWN_PERCENT = {
    "Cement": 13.0, "Sand": 8.3, "Aggregate": 5.6, "Steel": 15.7, "Paint": 2.8,
    "Bricks": 6.5, "Flooring": 4.6, "Windows": 2.8, "Doors": 3.7,
    "Transportation Costs": 4.6, "Architect & Design Costs": 6.5,
    "Labor Costs": 21.3, "Miscellaneous Costs": 4.6,
}


class CostModelUnavailable(Exception):
    """The model or metrics file is missing. Run train_model.py first."""


class InvalidCostInput(ValueError):
    """The request data failed validation. `errors` lists every problem found."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


_model = None
_metrics = None


def _load() -> None:
    """Load the model and metrics the first time they are needed."""
    global _model, _metrics
    if _model is not None and _metrics is not None:
        return
    try:
        _model = joblib.load(MODEL_PATH)
        _metrics = json.loads(METRICS_PATH.read_text())
    except FileNotFoundError as exc:
        _model, _metrics = None, None
        raise CostModelUnavailable(
            "Cost model not found. Run `python train_model.py` in the backend folder.") from exc
    log.info("Cost model loaded (%s)", _metrics.get("model"))


def get_metrics() -> dict:
    _load()
    return _metrics


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_input(payload: dict) -> dict:
    """Check the request body. Returns clean values or raises InvalidCostInput."""
    ranges = get_metrics()["input_ranges"]
    area_min, area_max = ranges["Area"]
    floors_min, floors_max = ranges["Floors"]
    errors: list[str] = []

    for key in ("area", "floors", "location", "quality", "construction_type"):
        if key not in payload:
            errors.append(f"Missing required field: {key}")
    if errors:
        raise InvalidCostInput(errors)

    area, floors = payload["area"], payload["floors"]

    if not _is_number(area):
        errors.append("area must be a number")
    elif not area_min <= area <= area_max:
        errors.append(f"area must be between {area_min} and {area_max} sq ft")

    if not _is_number(floors) or int(floors) != floors:
        errors.append("floors must be a whole number")
    elif not floors_min <= floors <= floors_max:
        errors.append(f"floors must be between {floors_min} and {floors_max}")

    for key, allowed in (("location", LOCATIONS), ("quality", QUALITIES),
                         ("construction_type", CONSTRUCTION_TYPES)):
        if payload[key] not in allowed:
            errors.append(f"{key} must be one of: {', '.join(allowed)}")

    if errors:
        raise InvalidCostInput(errors)

    return {"area": float(area), "floors": int(floors), "location": payload["location"],
            "quality": payload["quality"], "construction_type": payload["construction_type"]}


def estimate(clean: dict) -> dict:
    """Run the model. Returns the cost per sq ft, the total and a typical-error range."""
    _load()
    row = pd.DataFrame([{
        "Area": clean["area"], "Floors": clean["floors"], "Location": clean["location"],
        "Quality": clean["quality"], "Type": clean["construction_type"],
    }])
    per_sqft = float(_model.predict(row)[0])
    total = per_sqft * clean["area"]
    ratio = _metrics["estimate_range_ratio"]
    return {
        "cost_per_sqft": round(per_sqft, 2),
        "predicted_cost": round(total, 2),
        "estimate_low": round(total * ratio["low"], 2),
        "estimate_high": round(total * ratio["high"], 2),
    }
