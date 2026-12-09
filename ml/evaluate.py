"""
Model evaluation: discrimination (AUC, Gini, KS) and calibration.

Used by training only; the inference service never imports it.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve


def ks_statistic(y_true, y_pred):
    """Maximum distance between the score distributions of defaulters and non-defaulters."""
    fpr, tpr, _ = roc_curve(y_true, y_pred)
    return float((tpr - fpr).max())


def calibration_table(y_true, y_pred, bins=10):
    """Mean predicted PD vs observed default rate per decile of predicted PD."""
    df = pd.DataFrame({"pd": np.asarray(y_pred), "default": np.asarray(y_true)})
    deciles = pd.qcut(df["pd"], q=bins, duplicates="drop")
    return df.groupby(deciles, observed=True).agg(
        mean_pd=("pd", "mean"),
        observed_rate=("default", "mean"),
        count=("default", "size"),
    )


def plot_calibration(table, path):
    """Save the calibration curve (predicted vs observed) as a PNG."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    max_val = max(table["mean_pd"].max(), table["observed_rate"].max()) * 1.05
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot(
        [0, max_val], [0, max_val], linestyle="--", color="gray", label="Ideal calibration (y = x)"
    )
    ax.plot(table["mean_pd"], table["observed_rate"], marker="o", label="Model")
    ax.set_xlabel("Mean predicted PD")
    ax.set_ylabel("Observed default rate")
    ax.set_title("Calibration curve")
    ax.legend()
    ax.grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def evaluate_model(y_true, y_pred):
    """Return discrimination metrics and basic calibration as a dict."""
    y_true_arr = pd.Series(y_true).to_numpy()
    y_pred_arr = pd.Series(y_pred).to_numpy()
    auc = roc_auc_score(y_true_arr, y_pred_arr)
    return {
        "auc": float(auc),
        "gini": float(2 * auc - 1),
        "ks": float(ks_statistic(y_true_arr, y_pred_arr)),
        "mean_pd": float(y_pred_arr.mean()),
        "default_rate": float(y_true_arr.mean()),
    }
