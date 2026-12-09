"""Top SHAP reasons for one application, using LightGBM's built-in TreeSHAP."""

import numpy as np
import pandas as pd

TOP_REASONS = 5


def top_reasons(pipeline, df: pd.DataFrame, k: int = TOP_REASONS) -> list[dict]:
    """Return the k features with the largest SHAP contribution (log-odds) for one row."""
    features = pipeline.named_steps["features"].transform(df)
    contributions = pipeline.named_steps["model"].predict(features, pred_contrib=True)[0][:-1]
    top = np.argsort(-np.abs(contributions))[:k]

    reasons = []
    for i in top:
        reasons.append({"feature": features.columns[i], "impact": float(contributions[i])})
    return reasons
