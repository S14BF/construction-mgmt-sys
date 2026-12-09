"""Tests for the cost estimation API. Run from the backend folder:  pytest -q"""
import pytest
from flask import Flask

from app.routes.cost_estimation_routes import cost_estimation_bp

VALID = {"area": 1500, "floors": 2, "location": "Urban",
         "quality": "Standard", "construction_type": "Residential"}


@pytest.fixture()
def client():
    app = Flask(__name__)           # a tiny app: no database or chatbot needed
    app.register_blueprint(cost_estimation_bp)
    return app.test_client()


def test_predict_returns_estimate_with_range(client):
    resp = client.post("/predict", json=VALID)
    assert resp.status_code == 200
    body = resp.json
    assert body["estimate_low"] <= body["predicted_cost"] <= body["estimate_high"]
    assert body["cost_per_sqft"] > 0
    # cost_per_sqft is rounded to 2 decimals, so allow a tiny relative difference
    assert body["predicted_cost"] == pytest.approx(body["cost_per_sqft"] * 1500, rel=1e-4)


def test_breakdown_adds_up_to_total(client):
    body = client.post("/predict", json=VALID).json
    assert abs(sum(body["contributions"].values()) - body["predicted_cost"]) < 1


def test_premium_costs_more_than_basic(client):
    basic = client.post("/predict", json={**VALID, "quality": "Basic"}).json
    premium = client.post("/predict", json={**VALID, "quality": "Premium"}).json
    assert premium["predicted_cost"] > basic["predicted_cost"]


def test_missing_field_returns_400(client):
    bad = {k: v for k, v in VALID.items() if k != "floors"}
    resp = client.post("/predict", json=bad)
    assert resp.status_code == 400
    assert "Missing required field: floors" in resp.json["details"]


@pytest.mark.parametrize("change", [
    {"area": 100}, {"area": 999999}, {"area": "big"}, {"floors": 0}, {"floors": 2.5},
    {"location": "Mars"}, {"quality": "Luxury"}, {"construction_type": "Castle"},
])
def test_invalid_values_return_400(client, change):
    assert client.post("/predict", json={**VALID, **change}).status_code == 400


def test_non_json_body_returns_400(client):
    assert client.post("/predict", data="not json").status_code == 400


def test_model_info(client):
    resp = client.get("/model-info")
    assert resp.status_code == 200
    assert resp.json["model"] == "RandomForestRegressor"
    assert "SYNTHETIC" in resp.json["dataset"]["type"]
