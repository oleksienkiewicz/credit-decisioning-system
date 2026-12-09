"""Client of the scoring service: sends an application to FastAPI and returns its PD."""

import logging
from decimal import Decimal

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)

# Order matters: the application form shows its fields in this order.
SCORING_FIELDS = [
    "income",
    "credit_amount",
    "goods_price",
    "num_installments",
    "age_years",
    "employment_years",
    "income_type",
    "education",
    "owns_car",
    "housing_type",
    "ext_score_1",
    "ext_score_2",
    "ext_score_3",
]

TIMEOUT_SECONDS = 5.0


def build_payload(application):
    """Convert an application into the JSON payload of the scoring service."""
    payload = {}
    for name in SCORING_FIELDS:
        value = getattr(application, name)
        if isinstance(value, (Decimal, int)) and not isinstance(value, bool):
            value = float(value)
        payload[name] = value
    return payload


def score_application(application):
    """Send an application to /score. Return the result dict, or None on failure."""
    try:
        response = httpx.post(
            f"{settings.MODEL_SERVICE_URL}/score",
            json=build_payload(application),
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as error:
        logger.warning("Scoring service unavailable for application %s: %s", application.pk, error)
        return None
