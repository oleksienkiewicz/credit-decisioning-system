"""Decision thresholds from expected profit and analyst capacity, checked on the test set."""

from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ml.train import DOCS_DIR,ARTIFACTS_DIR, MODEL_VERSION, load_data, split_data

# Business assumptions, as shares of the loan amount.
PROFIT_RATE = 0.08          # net profit from a repaid loan
LGD = 0.70                  # share of exposure lost on default
EAD_RATE = 1.0              # exposure at default
MANUAL_REVIEW_SHARE = 0.10  # share of applications analysts can review

THRESHOLD_GRID = np.arange(0.01, 0.51, 0.01)

MODEL_PATH = ARTIFACTS_DIR / f"credit_model_{MODEL_VERSION}.joblib"
PLOT_PATH = DOCS_DIR / f"profit_curve_{MODEL_VERSION}.png"

def break_even_pd(profit_rate: float, lgd: float, ead_rate: float) -> float:
    """PD at which the expected result of a loan is zero."""
    return profit_rate / (profit_rate + lgd * ead_rate)


def review_band(pd_values: np.ndarray, pd_star: float, share: float) -> tuple[float, float]:
    """Lower and upper PD bounds of the manual review band centred on pd_star."""
    distances = np.abs(pd_values - pd_star) 
    radius = np.quantile(distances, share)
    lower = pd_star - radius
    upper = pd_star + radius
    return max(0, lower), upper 


def profit_curve(
    pd_values: np.ndarray,
    defaults: np.ndarray,
    amounts: np.ndarray,
    profit_rate: float = PROFIT_RATE,
    lgd: float = LGD,
) -> pd.DataFrame:
    """Bank result on real outcomes for each threshold: approve everyone with PD below it."""
    rows = []
    for threshold in THRESHOLD_GRID:
        approved = pd_values < threshold
        repaid = approved & (defaults == 0)
        defaulted = approved & (defaults == 1)

        profit = amounts[repaid].sum() * profit_rate
        loss = amounts[defaulted].sum() * lgd * EAD_RATE

        rows.append({
            "threshold": threshold,
            "approval_rate": approved.mean(),
            "result": profit - loss,
        })
    return pd.DataFrame(rows)


def band_summary(pd_values: np.ndarray, defaults: np.ndarray, lower: float, upper: float) -> pd.DataFrame:
    """Share of applications and observed default rate in each decision band."""
    bands = np.select(
        [pd_values < lower, pd_values <= upper],
        ["auto_approve", "manual_review"],
        default="auto_reject",
    )
    df = pd.DataFrame({"band": bands, "default": defaults})
    summary = df.groupby("band")["default"].agg(share="size", default_rate="mean")
    summary["share"] = summary["share"] / len(df)
    return summary.reindex(["auto_approve", "manual_review", "auto_reject"])




def plot_profit_curve(curve: pd.DataFrame, pd_star: float, band: tuple[float, float], path: Path) -> None:
    """Save the profit curve with the break-even PD and the review band marked."""
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(curve["threshold"], curve["result"] / 1e6, marker="o", markersize=3)
    ax.axvline(pd_star, color="red", linestyle="--", label=f"Break-even PD = {pd_star:.3f}")
    ax.axvspan(band[0], band[1], color="orange", alpha=0.2, label="Manual review band")
    ax.axhline(0, color="gray", linewidth=0.8)
    ax.set_xlabel("PD threshold (approve below)")
    ax.set_ylabel("Bank result on test set (millions)")
    ax.set_title(f"Profit curve, model {MODEL_VERSION}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    """Compute decision thresholds on valid, check them on test and save the profit curve."""
    artifact = joblib.load(MODEL_PATH)
    model = artifact["pipeline"]
    X, y = load_data()
    X_train, X_valid, X_test, y_train, y_valid, y_test = split_data(X, y)  # dopasuj kolejność

    pd_valid = model.predict_proba(X_valid)[:, 1]
    pd_test = model.predict_proba(X_test)[:, 1]
    defaults_test = np.asarray(y_test)
    amounts_test = np.asarray(X_test["credit_amount"])

    pd_star = break_even_pd(PROFIT_RATE, LGD, EAD_RATE)
    lower, upper = review_band(pd_valid, pd_star, MANUAL_REVIEW_SHARE)

    curve = profit_curve(pd_test, defaults_test, amounts_test)
    best = curve.loc[curve["result"].idxmax()]
    summary = band_summary(pd_test, defaults_test, lower, upper)

    print(f"Model: {MODEL_VERSION}")
    print(f"Break-even PD: {pd_star:.3f}")
    print(f"Manual review band (valid): {lower:.3f} - {upper:.3f}")
    print(
        f"Best threshold on test: {best['threshold']:.2f} "
        f"(result {best['result'] / 1e6:.1f}M, approval rate {best['approval_rate']:.1%})"
    )
    print(summary.round(3))

    plot_profit_curve(curve, pd_star, (lower, upper), PLOT_PATH)


if __name__ == "__main__":
    main()
