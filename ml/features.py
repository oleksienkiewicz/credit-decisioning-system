"""
Shared feature code for training and the inference service.

Turns contract fields into the exact columns the model receives: sets dtypes,
adds derived features and returns them in a fixed order. Using the same code
in training and in production prevents training-serving skew.

Run directly for a quick sanity check on the prepared parquet.
"""

from pathlib import Path

import numpy as np
import pandas as pd

CATEGORICAL_COLUMNS = ["income_type", "education", "housing_type"]

NUMERICAL_COLUMNS = [
    "income",
    "credit_amount",
    "num_installments",
    "age_years",
    "employment_years",
    "ext_score_1",
    "ext_score_2",
    "ext_score_3",
    "goods_price",
]

BOOLEAN_COLUMNS = ["owns_car"]

FEATURE_COLUMNS = [
    # contract fields
    "income",
    "credit_amount",
    "num_installments",
    "age_years",
    "employment_years",
    "income_type",
    "education",
    "ext_score_1",
    "ext_score_2",
    "ext_score_3",
    "goods_price",
    "owns_car",
    "housing_type",
    # derived
    "installment_amount",
    "credit_to_income",
    "installment_to_income",
    "employment_missing",
    "goods_to_credit",
]

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = REPO_ROOT / "data" / "processed" / "applications.parquet"


def add_features(df):
    """Add derived features and return model columns in a fixed order."""
    df = df.copy()
    df[NUMERICAL_COLUMNS] = df[NUMERICAL_COLUMNS].astype(float)
    df[CATEGORICAL_COLUMNS] = df[CATEGORICAL_COLUMNS].astype("category")
    df[BOOLEAN_COLUMNS] = df[BOOLEAN_COLUMNS].astype("int")

    df["installment_amount"] = df["credit_amount"] / df["num_installments"]
    df["credit_to_income"] = df["credit_amount"] / df["income"]
    df["installment_to_income"] = df["installment_amount"] / df["income"]
    df["employment_missing"] = df["employment_years"].isna().astype(int)
    df["goods_to_credit"] = df["goods_price"] / df["credit_amount"]

    return df[FEATURE_COLUMNS]


def main():
    """Sanity check on the prepared parquet."""
    df = pd.read_parquet(DATA_PATH)
    df = add_features(df)
    df.info()

    print(f"employment_missing: {df['employment_missing'].sum():,}")

    derived = [
        "installment_amount",
        "credit_to_income",
        "installment_to_income",
        "employment_missing",
        "goods_to_credit",
    ]
    print(np.isinf(df[derived]).sum())


if __name__ == "__main__":
    main()
