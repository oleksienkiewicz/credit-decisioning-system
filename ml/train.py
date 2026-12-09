"""
Train the credit risk model with early stopping and save a versioned artifact.

Run from the repo root: python -m ml.train
"""

from datetime import datetime, timezone
from pathlib import Path

import joblib
import lightgbm as lgb
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer

from ml.evaluate import calibration_table, evaluate_model, plot_calibration
from ml.features import add_features

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = REPO_ROOT / "data" / "processed" / "applications.parquet"
ARTIFACTS_DIR = REPO_ROOT / "artifacts"
DOCS_DIR = REPO_ROOT / "docs"  # calibration plot for the README

MODEL_VERSION = "v2"
TARGET = "target"
VALID_SIZE = 0.2
TEST_SIZE = 0.2
RANDOM_STATE = 42
EARLY_STOPPING_ROUNDS = 50


def load_data():
    """Read the prepared parquet and split it into contract fields (X) and target (y)."""
    df = pd.read_parquet(DATA_PATH)
    X = df.drop(columns=[TARGET])
    y = df[TARGET]
    return X, y


def split_data(X, y):
    """Split into train, validation and test sets, stratified by target."""
    X_temp, X_test, y_temp, y_test = train_test_split(
        X, y, stratify=y, test_size=TEST_SIZE, random_state=RANDOM_STATE
    )
    X_train, X_valid, y_train, y_valid = train_test_split(
        X_temp,
        y_temp,
        stratify=y_temp,
        test_size=VALID_SIZE / (1 - TEST_SIZE),
        random_state=RANDOM_STATE,
    )

    return X_train, X_valid, X_test, y_train, y_valid, y_test


def build_pipeline():
    """Return an unfitted pipeline: feature code -> LightGBM."""
    model = LGBMClassifier(
        n_estimators=2000,
        learning_rate=0.05,
        random_state=RANDOM_STATE,
        verbose=-1,
    )
    features = FunctionTransformer(add_features)
    return Pipeline([("features", features), ("model", model)])


def fit_pipeline(pipeline, X_train, y_train, X_valid, y_valid):
    """Fit with early stopping on the validation set."""
    pipeline.fit(
        X_train,
        y_train,
        model__eval_X=add_features(X_valid),
        model__eval_y=y_valid,
        model__eval_metric="auc",
        model__callbacks=[lgb.early_stopping(EARLY_STOPPING_ROUNDS, verbose=False)],
    )
    return pipeline


def save_artifact(pipeline, metrics, input_columns):
    """Save the pipeline with metadata as one file and return its path."""
    ARTIFACTS_DIR.mkdir(exist_ok=True, parents=True)
    artifact = {
        "pipeline": pipeline,
        "metrics": metrics,
        "input_columns": input_columns,
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    path = ARTIFACTS_DIR / f"credit_model_{MODEL_VERSION}.joblib"
    joblib.dump(artifact, path)
    return path


def check_artifact(path, X_sample):
    """Simulate the inference service: load the artifact and score raw rows."""
    artifact = joblib.load(path)
    pd_values = artifact["pipeline"].predict_proba(X_sample)[:, 1]
    print(f"Sample PDs: {pd_values}")


def main():
    X, y = load_data()
    X_train, X_valid, X_test, y_train, y_valid, y_test = split_data(X, y)

    pipeline = fit_pipeline(build_pipeline(), X_train, y_train, X_valid, y_valid)
    best_iteration = pipeline.named_steps["model"].best_iteration_
    print(f"Best iteration: {best_iteration}")

    y_pred = pipeline.predict_proba(X_test)[:, 1]
    metrics = evaluate_model(y_test, y_pred)
    metrics["best_iteration"] = int(best_iteration)

    table = calibration_table(y_test, y_pred)
    print(table)
    plot_calibration(table, DOCS_DIR / f"calibration_{MODEL_VERSION}.png")

    print(f"Metrics: {metrics}")
    path = save_artifact(pipeline, metrics, list(X.columns))
    print(f"Artifact: {path}")
    check_artifact(path, X_test.head(3))


if __name__ == "__main__":
    main()
