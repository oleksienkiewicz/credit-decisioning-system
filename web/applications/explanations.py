"""Human-readable decision reasons from the raw SHAP reasons returned by the scoring service."""

# Model feature -> label shown in the app. The three external scores share one label,
# so they collapse into a single reason.
FEATURE_LABELS = {
    "income": "Income",
    "credit_amount": "Loan amount",
    "goods_price": "Price of financed goods",
    "num_installments": "Number of installments",
    "age_years": "Age",
    "employment_years": "Years employed",
    "income_type": "Income source",
    "education": "Education",
    "owns_car": "Car ownership",
    "housing_type": "Housing",
    "ext_score_1": "External credit scores",
    "ext_score_2": "External credit scores",
    "ext_score_3": "External credit scores",
    "installment_amount": "Monthly installment",
    "credit_to_income": "Loan amount relative to income",
    "installment_to_income": "Installment relative to income",
    "employment_missing": "No employment history",
    "goods_to_credit": "Goods price relative to loan amount",
}


def describe_reasons(reasons, only_raising=False, limit=3):
    """Turn raw reasons into up to `limit` labelled reasons, merging features with the same label."""
    described = []
    seen = set()
    for reason in reasons:
        feature_name = reason["feature"]
        impact = reason["impact"]
        if only_raising and impact <= 0:
            continue

        label = FEATURE_LABELS.get(feature_name, feature_name)
        if label in seen:
            continue

        seen.add(label)
        described.append({"label": label, "raises_risk": impact > 0})
        if len(described) == limit:
            break
    return described
