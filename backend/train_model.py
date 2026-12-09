"""Train the construction cost estimation model (Random Forest).

What this script does
---------------------
1. Loads construction_cost_dataset.csv (synthetic, rate-based; see DATA_README.md)
2. Sets aside a test set that is never used for tuning
3. Tunes the Random Forest settings with 5-fold cross-validation (grid search)
4. Compares it with a naive baseline (always predict the average)
5. Evaluates the tuned model ONCE on the held-out test set
6. Measures a typical error range from out-of-fold predictions
7. Saves the model (model/cost_model.joblib) and its metrics (model/metrics.json)

Run:  python train_model.py
Needs: pandas numpy scikit-learn joblib
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import (GridSearchCV, KFold, cross_val_predict,
                                     cross_validate, train_test_split)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------
HERE = Path(__file__).parent
DATA_PATH = HERE / "construction_cost_dataset.csv"
MODEL_DIR = HERE / "model"
MODEL_PATH = MODEL_DIR / "cost_model.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"

NUMERIC_FEATURES = ["Area", "Floors"]
CATEGORICAL_FEATURES = ["Location", "Quality", "Type"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET = "CostPerSqFt"          # we predict cost per sq ft, then multiply by area

RANDOM_STATE = 42
TEST_SIZE = 0.20
CV_FOLDS = 5

# Random Forest settings to try (every combination is cross-validated)
PARAM_GRID = {
    "model__n_estimators": [200, 400],
    "model__max_depth": [None, 10, 20],
    "model__min_samples_leaf": [1, 2, 4],
}


# ----------------------------------------------------------------------------
# Building blocks
# ----------------------------------------------------------------------------
def make_preprocessor() -> ColumnTransformer:
    """Pass numbers through, one-hot encode the categories.

    Trees do not need scaling. handle_unknown="ignore" means an unseen
    category at prediction time will not crash the API.
    """
    return ColumnTransformer(
        transformers=[
            ("num", "passthrough", NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ]
    )


def make_forest_pipeline(**forest_params) -> Pipeline:
    """Preprocess -> Random Forest, as one object."""
    return Pipeline([
        ("prep", make_preprocessor()),
        ("model", RandomForestRegressor(random_state=RANDOM_STATE, n_jobs=-1, **forest_params)),
    ])


def mape(y_true, y_pred) -> float:
    """Mean absolute percentage error, in percent."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    return float(np.mean(np.abs(y_true - y_pred) / y_true) * 100)


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def main() -> None:
    # 1. Load and check the data -------------------------------------------------
    df = pd.read_csv(DATA_PATH)
    missing = [c for c in FEATURES + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing columns: {missing}")
    if df[FEATURES + [TARGET]].isna().any().any():
        raise ValueError("Dataset has missing values. Clean it first.")
    print(f"Loaded {len(df)} rows from {DATA_PATH.name}")

    X, y = df[FEATURES], df[TARGET]

    # 2. Hold out a test set that is NOT used for tuning -------------------------
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE, stratify=df["Type"])
    print(f"Train: {len(X_train)} rows | Test: {len(X_test)} rows")

    kfold = KFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)

    # 3. Baseline: always predict the average cost per sq ft ----------------------
    baseline = Pipeline([("prep", make_preprocessor()), ("model", DummyRegressor(strategy="mean"))])
    base_cv = cross_validate(baseline, X_train, y_train, cv=kfold,
                             scoring={"mae": "neg_mean_absolute_error", "r2": "r2"})
    baseline_summary = {"mae_mean": float(-base_cv["test_mae"].mean()),
                        "r2_mean": float(base_cv["test_r2"].mean())}
    print(f"\nBaseline (always the average): CV MAE {baseline_summary['mae_mean']:.1f} INR/sq ft")

    # 4. Tune the Random Forest with grid search + cross-validation ---------------
    n_combos = int(np.prod([len(v) for v in PARAM_GRID.values()]))
    print(f"Tuning Random Forest: {n_combos} settings x {CV_FOLDS} folds ...")
    search = GridSearchCV(
        make_forest_pipeline(), PARAM_GRID, cv=kfold,
        scoring="neg_mean_absolute_error", n_jobs=1, refit=True)
    search.fit(X_train, y_train)

    best_params = {k.replace("model__", ""): v for k, v in search.best_params_.items()}
    cv_mae = float(-search.best_score_)
    best_idx = search.best_index_
    cv_mae_std = float(search.cv_results_["std_test_score"][best_idx])
    print(f"Best settings: {best_params}")
    print(f"Cross-validated MAE: {cv_mae:.1f} (+/- {cv_mae_std:.1f}) INR/sq ft")
    print(f"That is {(1 - cv_mae / baseline_summary['mae_mean']) * 100:.0f}% lower error than the baseline")

    # 5. Typical error range from out-of-fold predictions -------------------------
    # Each training row is predicted by a model that never saw it. The ratio
    # actual / predicted shows how far off the model usually is.
    oof_pred = cross_val_predict(make_forest_pipeline(**best_params), X_train, y_train, cv=kfold)
    ratio = y_train.to_numpy() / oof_pred
    ratio_low, ratio_high = (float(v) for v in np.percentile(ratio, [5, 95]))
    print(f"90% of out-of-fold estimates fall within x{ratio_low:.3f} to x{ratio_high:.3f} of the actual")

    # 6. Test ONCE on the held-out set ---------------------------------------------
    test_pred = search.best_estimator_.predict(X_test)
    test_metrics = {
        "mae_inr_per_sqft": float(mean_absolute_error(y_test, test_pred)),
        "rmse_inr_per_sqft": float(np.sqrt(mean_squared_error(y_test, test_pred))),
        "r2": float(r2_score(y_test, test_pred)),
        "mape_percent": mape(y_test, test_pred),
    }
    print("\nHeld-out test set:")
    print(f"  MAE  {test_metrics['mae_inr_per_sqft']:.1f} INR/sq ft")
    print(f"  RMSE {test_metrics['rmse_inr_per_sqft']:.1f} INR/sq ft")
    print(f"  R2   {test_metrics['r2']:.4f}")
    print(f"  MAPE {test_metrics['mape_percent']:.2f}%")

    # 7. Which inputs matter most? ---------------------------------------------------
    fitted = search.best_estimator_
    names = fitted.named_steps["prep"].get_feature_names_out()
    importances = fitted.named_steps["model"].feature_importances_
    top = sorted(zip(names, importances), key=lambda t: t[1], reverse=True)
    feature_importance = {n.split("__", 1)[-1]: round(float(v), 4) for n, v in top}
    print("\nMost important inputs:")
    for n, v in list(feature_importance.items())[:6]:
        print(f"  {n:<24} {v:.3f}")

    # 8. Retrain on train + test so the saved model uses every row ------------------
    # (The reported test numbers above come from the earlier fit.)
    final_model = make_forest_pipeline(**best_params).fit(X, y)

    # 9. Save the model and its metrics ----------------------------------------------
    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(final_model, MODEL_PATH)

    metrics = {
        "trained_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": {
            "file": DATA_PATH.name,
            "rows": int(len(df)),
            "type": "SYNTHETIC (rate-based). A high score here does NOT mean real-world accuracy.",
        },
        "features": FEATURES,
        "target": TARGET,
        "input_ranges": {
            "Area": [int(df["Area"].min()), int(df["Area"].max())],
            "Floors": [int(df["Floors"].min()), int(df["Floors"].max())],
            "note": "Random Forests cannot extrapolate. Estimates outside these ranges are unreliable.",
        },
        "model": "RandomForestRegressor",
        "best_params": best_params,
        "baseline_cv": baseline_summary,
        "cross_validation": {"mae_mean": cv_mae, "mae_std": cv_mae_std, "folds": CV_FOLDS},
        "test_metrics": test_metrics,
        "feature_importance": feature_importance,
        "estimate_range_ratio": {"low": ratio_low, "high": ratio_high,
                                 "meaning": "range = estimate x low .. estimate x high (90% of out-of-fold cases)"},
        "library_versions": {"scikit-learn": sklearn.__version__,
                             "pandas": pd.__version__, "numpy": np.__version__},
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    print(f"\nSaved model   -> {MODEL_PATH}")
    print(f"Saved metrics -> {METRICS_PATH}")

    # 10. Smoke test: one prediction --------------------------------------------------
    sample = pd.DataFrame([{"Area": 1500, "Floors": 2, "Location": "Urban",
                            "Quality": "Standard", "Type": "Residential"}])
    per_sqft = float(final_model.predict(sample)[0])
    total = per_sqft * 1500
    print("\nSample: 1500 sq ft, 2 floors, Urban, Standard, Residential")
    print(f"  {per_sqft:,.0f} INR/sq ft  ->  total about {total:,.0f} INR"
          f"  (range {total * ratio_low:,.0f} to {total * ratio_high:,.0f})")


if __name__ == "__main__":
    main()
