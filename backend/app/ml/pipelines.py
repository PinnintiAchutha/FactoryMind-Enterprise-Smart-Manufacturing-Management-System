"""Six production Scikit-learn ML pipelines for FactoryMind intelligence."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, IsolationForest, RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


@dataclass
class TrainedArtifact:
    model_key: str
    display_name: str
    algorithm: str
    task_type: str
    artifact_path: Path
    training_rows: int
    feature_names: List[str]
    validation_metrics: Dict[str, Any]


def train_machine_failure_model(csv_path: Path, artifacts_dir: Path) -> TrainedArtifact:
    df = pd.read_csv(csv_path)
    features = [
        "temperature_c",
        "vibration_mm_s",
        "pressure_bar",
        "rpm",
        "power_kw",
        "operating_hours",
        "days_since_maintenance",
    ]
    X = df[features]
    y = df["failure_label"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", RandomForestClassifier(n_estimators=160, max_depth=10, random_state=42, class_weight="balanced")),
        ]
    )
    pipe.fit(X_train, y_train)
    preds = pipe.predict(X_test)
    probs = pipe.predict_proba(X_test)[:, 1]

    metrics = {
        "accuracy": round(float(accuracy_score(y_test, preds)), 4),
        "precision": round(float(precision_score(y_test, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, preds, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, preds, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, probs)), 4),
        "test_samples": int(len(y_test)),
    }
    artifact_path = artifacts_dir / "machine_failure.joblib"
    joblib.dump({"pipeline": pipe, "features": features, "metrics": metrics}, artifact_path)

    return TrainedArtifact(
        model_key="machine_failure",
        display_name="Machine Failure Predictor",
        algorithm="RandomForestClassifier + StandardScaler",
        task_type="classification",
        artifact_path=artifact_path,
        training_rows=len(X_train),
        feature_names=features,
        validation_metrics=metrics,
    )


def train_demand_forecast_model(csv_path: Path, artifacts_dir: Path) -> TrainedArtifact:
    df = pd.read_csv(csv_path)
    features = [
        "month",
        "day_of_week",
        "promo_active",
        "unit_price",
        "lag_7d_units",
        "lag_30d_avg_units",
        "backlog_units",
    ]
    X = df[features]
    y = df["demand_units"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("reg", GradientBoostingRegressor(n_estimators=180, max_depth=4, learning_rate=0.07, random_state=42)),
        ]
    )
    pipe.fit(X_train, y_train)
    preds = pipe.predict(X_test)

    metrics = {
        "r2_score": round(float(r2_score(y_test, preds)), 4),
        "mae": round(float(mean_absolute_error(y_test, preds)), 2),
        "rmse": round(float(root_mean_squared_error(y_test, preds)), 2),
        "test_samples": int(len(y_test)),
    }
    artifact_path = artifacts_dir / "demand_forecast.joblib"
    joblib.dump({"pipeline": pipe, "features": features, "metrics": metrics}, artifact_path)

    return TrainedArtifact(
        model_key="demand_forecast",
        display_name="Production Demand Forecaster",
        algorithm="GradientBoostingRegressor",
        task_type="regression",
        artifact_path=artifact_path,
        training_rows=len(X_train),
        feature_names=features,
        validation_metrics=metrics,
    )


def train_inventory_requirement_model(csv_path: Path, artifacts_dir: Path) -> TrainedArtifact:
    df = pd.read_csv(csv_path)
    features = [
        "current_stock",
        "daily_production_rate",
        "material_per_unit",
        "lead_time_days",
        "safety_stock",
        "supplier_reliability",
    ]
    X = df[features]
    y = df["recommended_reorder_qty"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("reg", RandomForestRegressor(n_estimators=150, max_depth=12, random_state=42)),
        ]
    )
    pipe.fit(X_train, y_train)
    preds = pipe.predict(X_test)

    metrics = {
        "r2_score": round(float(r2_score(y_test, preds)), 4),
        "mae": round(float(mean_absolute_error(y_test, preds)), 2),
        "rmse": round(float(root_mean_squared_error(y_test, preds)), 2),
        "test_samples": int(len(y_test)),
    }
    artifact_path = artifacts_dir / "inventory_requirement.joblib"
    joblib.dump({"pipeline": pipe, "features": features, "metrics": metrics}, artifact_path)

    return TrainedArtifact(
        model_key="inventory_requirement",
        display_name="Inventory Requirement Forecaster",
        algorithm="RandomForestRegressor",
        task_type="regression",
        artifact_path=artifact_path,
        training_rows=len(X_train),
        feature_names=features,
        validation_metrics=metrics,
    )


def train_defect_classification_model(csv_path: Path, artifacts_dir: Path) -> TrainedArtifact:
    df = pd.read_csv(csv_path)
    features = [
        "temperature_c",
        "vibration_mm_s",
        "cycle_time_sec",
        "material_thickness_mm",
        "operator_experience_yrs",
        "line_speed_pct",
    ]
    X = df[features]
    y = df["defect_class"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", RandomForestClassifier(n_estimators=160, max_depth=12, random_state=42, class_weight="balanced")),
        ]
    )
    pipe.fit(X_train, y_train)
    preds = pipe.predict(X_test)

    metrics = {
        "accuracy": round(float(accuracy_score(y_test, preds)), 4),
        "f1_weighted": round(float(f1_score(y_test, preds, average="weighted", zero_division=0)), 4),
        "precision_weighted": round(float(precision_score(y_test, preds, average="weighted", zero_division=0)), 4),
        "recall_weighted": round(float(recall_score(y_test, preds, average="weighted", zero_division=0)), 4),
        "classes": list(pipe.named_steps["clf"].classes_),
        "test_samples": int(len(y_test)),
    }
    artifact_path = artifacts_dir / "defect_classification.joblib"
    joblib.dump({"pipeline": pipe, "features": features, "metrics": metrics}, artifact_path)

    return TrainedArtifact(
        model_key="defect_classification",
        display_name="Product Defect Classifier",
        algorithm="RandomForestClassifier (Multi-class)",
        task_type="classification",
        artifact_path=artifact_path,
        training_rows=len(X_train),
        feature_names=features,
        validation_metrics=metrics,
    )


def train_efficiency_prediction_model(csv_path: Path, artifacts_dir: Path) -> TrainedArtifact:
    df = pd.read_csv(csv_path)
    features = [
        "planned_runtime_min",
        "downtime_min",
        "ideal_cycle_sec",
        "units_produced",
        "defective_units",
        "shift_workers",
        "machine_health_score",
    ]
    X = df[features]
    y = df["oee_pct"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("reg", GradientBoostingRegressor(n_estimators=160, max_depth=4, learning_rate=0.07, random_state=42)),
        ]
    )
    pipe.fit(X_train, y_train)
    preds = pipe.predict(X_test)

    metrics = {
        "r2_score": round(float(r2_score(y_test, preds)), 4),
        "mae": round(float(mean_absolute_error(y_test, preds)), 2),
        "rmse": round(float(root_mean_squared_error(y_test, preds)), 2),
        "test_samples": int(len(y_test)),
    }
    artifact_path = artifacts_dir / "efficiency_prediction.joblib"
    joblib.dump({"pipeline": pipe, "features": features, "metrics": metrics}, artifact_path)

    return TrainedArtifact(
        model_key="efficiency_prediction",
        display_name="Production OEE Efficiency Predictor",
        algorithm="GradientBoostingRegressor",
        task_type="regression",
        artifact_path=artifact_path,
        training_rows=len(X_train),
        feature_names=features,
        validation_metrics=metrics,
    )


def train_anomaly_detection_model(csv_path: Path, artifacts_dir: Path) -> TrainedArtifact:
    df = pd.read_csv(csv_path)
    features = ["temperature_c", "vibration_mm_s", "pressure_bar", "rpm", "power_kw"]
    X = df[features]
    y_true = df["is_injected_anomaly"]
    X_train, X_test, _, y_test = train_test_split(X, y_true, test_size=0.2, random_state=42, stratify=y_true)

    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("iso", IsolationForest(n_estimators=150, contamination=0.07, random_state=42)),
        ]
    )
    pipe.fit(X_train)
    raw_preds = pipe.predict(X_test)  # -1 anomaly, 1 normal
    pred_flags = np.where(raw_preds == -1, 1, 0)

    metrics = {
        "accuracy": round(float(accuracy_score(y_test, pred_flags)), 4),
        "precision": round(float(precision_score(y_test, pred_flags, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, pred_flags, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, pred_flags, zero_division=0)), 4),
        "detected_anomaly_rate": round(float(pred_flags.mean()), 4),
        "test_samples": int(len(y_test)),
    }
    artifact_path = artifacts_dir / "anomaly_detection.joblib"
    joblib.dump({"pipeline": pipe, "features": features, "metrics": metrics}, artifact_path)

    return TrainedArtifact(
        model_key="anomaly_detection",
        display_name="Machine Sensor Anomaly Detector",
        algorithm="IsolationForest + StandardScaler",
        task_type="anomaly_detection",
        artifact_path=artifact_path,
        training_rows=len(X_train),
        feature_names=features,
        validation_metrics=metrics,
    )
