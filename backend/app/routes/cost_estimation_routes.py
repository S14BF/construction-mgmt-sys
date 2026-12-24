"""Cost estimation endpoints: POST /predict and GET /model-info."""
import logging

from flask import Blueprint, jsonify, request

from ..cost_model import (COST_BREAKDOWN_PERCENT, CostModelUnavailable, InvalidCostInput,
                          estimate, get_metrics, validate_input)
from ..security import roles_required

log = logging.getLogger(__name__)
cost_estimation_bp = Blueprint("cost_estimation", __name__)
COST_ESTIMATE_DISCLAIMER = (
    "Indicative only, based on synthetic data. Not a quotation."
)


@cost_estimation_bp.route("/predict", methods=["POST"])
@roles_required("Owner")
def predict_cost():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    try:
        result = estimate(validate_input(payload))
    except InvalidCostInput as exc:
        return jsonify({"error": "Invalid input", "details": exc.errors}), 400
    except CostModelUnavailable as exc:
        log.error("%s", exc)
        return jsonify({"error": str(exc)}), 503
    except Exception:
        log.exception("Unexpected error in /predict")
        return jsonify({"error": "An unexpected error occurred"}), 500

    total = result["predicted_cost"]
    contributions = {name: round(total * pct / 100, 2)
                     for name, pct in COST_BREAKDOWN_PERCENT.items()}
    return jsonify({
        **result,
        "contributions": contributions,
        "percentage_contributions": COST_BREAKDOWN_PERCENT,
        "disclaimer": COST_ESTIMATE_DISCLAIMER,
    })


@cost_estimation_bp.route("/model-info", methods=["GET"])
@roles_required("Owner")
def model_info():
    try:
        return jsonify(get_metrics())
    except CostModelUnavailable as exc:
        return jsonify({"error": str(exc)}), 503
