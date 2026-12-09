"""
Prepare Home Credit training data (cash loans only).

Reads the raw CSV, renames columns to the contract names and converts them
to human units. Run once, offline: python -m ml.prepare_data

Deliberately does not impute, encode, derive features or split the data:
that belongs to the feature code, which must behave the same in production.
"""

from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = REPO_ROOT / "data" / "raw" / "application_train.csv"
OUTPUT_PATH = REPO_ROOT / "data" / "processed" / "applications.parquet"

COLUMNS = {
    "AMT_INCOME_TOTAL": "income",
    "AMT_CREDIT": "credit_amount",
    "AMT_ANNUITY": "annuity",
    "DAYS_BIRTH": "age_years",
    "DAYS_EMPLOYED": "employment_years",
    "NAME_INCOME_TYPE": "income_type",
    "NAME_EDUCATION_TYPE": "education",
    "EXT_SOURCE_1": "ext_score_1",
    "EXT_SOURCE_2": "ext_score_2",
    "EXT_SOURCE_3": "ext_score_3",
    "TARGET": "target",
    "AMT_GOODS_PRICE": "goods_price",
    "FLAG_OWN_CAR": "owns_car",
    "NAME_HOUSING_TYPE": "housing_type",
    "NAME_CONTRACT_TYPE": "contract_type",
}

EMPLOYED_PLACEHOLDER = 365243  # DAYS_EMPLOYED code for "no employment"
DAYS_PER_YEAR = 365.25

INCOME_TYPES_KEPT = ["Working", "Commercial associate", "Pensioner", "State servant"]
HOUSING_TYPES_KEPT = [
    "House / apartment",
    "With parents",
    "Municipal apartment",
    "Rented apartment",
]


def load_data():
    """Read the raw CSV and rename columns to contract names."""
    df = pd.read_csv(RAW_PATH, usecols=list(COLUMNS))
    df = df.rename(columns=COLUMNS)
    return df


def keep_cash_loans(df):
    """Keep cash loans only and drop the contract type column."""
    df = df[df["contract_type"] == "Cash loans"].drop("contract_type", axis=1)
    return df


def drop_missing_annuity(df):
    """Drop rows without an annuity (the number of instalments cannot be computed)."""
    df = df.dropna(subset=["annuity"])
    return df


def convert_units(df):
    """Convert days to years, annuity to number of instalments and Y/N flags to booleans."""
    mask = df["employment_years"] != EMPLOYED_PLACEHOLDER
    df["employment_years"] = df["employment_years"].where(mask)
    df["employment_years"] = df["employment_years"] / -DAYS_PER_YEAR
    df["age_years"] = df["age_years"] / -DAYS_PER_YEAR
    df["num_installments"] = df["credit_amount"] / df["annuity"]
    df["owns_car"] = df["owns_car"] == "Y"

    df = df.drop("annuity", axis=1)
    return df


def combine_categories(df):
    """Merge rare income and housing types into 'Other'."""
    mask = df["income_type"].isin(INCOME_TYPES_KEPT)
    df["income_type"] = df["income_type"].where(mask, "Other")

    mask = df["housing_type"].isin(HOUSING_TYPES_KEPT)
    df["housing_type"] = df["housing_type"].where(mask, "Other")

    return df


def save_data(df):
    """Save the prepared dataset to parquet."""
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUTPUT_PATH, index=False)


def print_summary(df):
    """Print sanity checks for the prepared dataset."""
    print(f"Missing employment_years: {df['employment_years'].isna().sum():,} (expected: 52,008)")
    print(f"Age: {df['age_years'].min():.1f}-{df['age_years'].max():.1f} years")
    print(f"Instalments: {df['num_installments'].min():.1f}-{df['num_installments'].max():.1f}")
    print(f"Missing goods_price: {df['goods_price'].isna().sum():,} (expected: 0)")
    goods_to_credit = df["goods_price"] / df["credit_amount"]
    print(f"Goods/credit ratio: {goods_to_credit.min():.2f}-{goods_to_credit.max():.2f}")


def main():
    df = load_data()
    print(f"Loaded: {len(df):,} rows")

    n_before = len(df)
    df = keep_cash_loans(df)
    print(f"Dropped (revolving loans): {n_before - len(df):,} rows")

    n_before = len(df)
    df = drop_missing_annuity(df)
    print(f"Dropped (missing annuity): {n_before - len(df):,} rows")

    df = convert_units(df)
    df = combine_categories(df)
    print_summary(df)

    save_data(df)
    print(f"Saved: {len(df):,} rows -> {OUTPUT_PATH.name}")


if __name__ == "__main__":
    main()
