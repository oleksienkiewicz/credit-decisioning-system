"""Application process: knock-out rule, scoring, decision and analyst review."""

from django.db import transaction
from django.utils import timezone

from .models import LoanApplication
from .scoring_client import score_application

# Decision bands from ml/thresholds.py (model v2, profit 8%, LGD 70%, 10% to analysts).
APPROVE_BELOW = 0.087
REJECT_ABOVE = 0.118

# Knock-out rule: the loan must be repaid before this age.
MAX_AGE_AT_MATURITY = 70


class ReviewNotAllowed(Exception):
    """Raised when an analyst action breaks a review rule (limit, ownership, missing reason)."""


def knockout_reason(application):
    """Return the reason if the application fails a knock-out rule, otherwise None."""
    age_at_maturity = application.age_years + application.num_installments / 12
    if age_at_maturity > MAX_AGE_AT_MATURITY:
        return f"Age at loan maturity {age_at_maturity:.1f} exceeds {MAX_AGE_AT_MATURITY}"
    return None


def decide_status(probability_of_default):
    """Map a PD to an application status using the decision thresholds."""
    if probability_of_default < APPROVE_BELOW:
        return LoanApplication.Status.AUTO_APPROVED
    if probability_of_default > REJECT_ABOVE:
        return LoanApplication.Status.AUTO_REJECTED
    return LoanApplication.Status.MANUAL_REVIEW


def submit_application(data, applicant):
    """Create an application for the applicant from validated data, run the process and return it."""
    application = LoanApplication.objects.create(**data,  applicant=applicant)

    reason = knockout_reason(application)
    if reason is not None:
        application.transition_to(LoanApplication.Status.AUTO_REJECTED)
        application.rejection_reason = reason
        application.save()
        return application

    result = score_application(application)
    if result is None:
        return application

    pd_value = result["probability_of_default"]
    application.probability_of_default = pd_value
    application.reasons = result["reasons"]
    application.model_version = result["model_version"]

    status = decide_status(pd_value)
    application.transition_to(status)
    if status == LoanApplication.Status.AUTO_REJECTED:
        application.rejection_reason = f"PD {pd_value:.4f} above threshold {REJECT_ABOVE}"

    application.save()
    return application


def _get_locked(application_id):
    """Fetch an application and lock its row until the end of the current transaction."""
    return LoanApplication.objects.select_for_update().get(pk=application_id)


def take_application(application_id, analyst):
    """Assign an application from the queue to the analyst (one at a time)."""
    with transaction.atomic():
        application = _get_locked(application_id)
        if analyst.assigned_applications.filter(status=LoanApplication.Status.IN_REVIEW).exists():
            raise ReviewNotAllowed("Analyst already has an application in review.")
        application.transition_to(LoanApplication.Status.IN_REVIEW)
        application.assigned_to = analyst
        application.save()
    return application


def release_application(application_id, analyst):
    """Return an application to the queue; only its assigned analyst can do it."""
    with transaction.atomic():
        application = _get_locked(application_id)
        if application.assigned_to != analyst:
            raise ReviewNotAllowed("Only the assigned analyst can release this application.")
        application.transition_to(LoanApplication.Status.MANUAL_REVIEW)
        application.assigned_to = None
        application.save()
    return application


def decide_manually(application_id, analyst, approve, comment):
    """Approve or reject an application in review; a rejection needs a reason."""
    with transaction.atomic():
        application = _get_locked(application_id)
        if application.assigned_to != analyst:
            raise ReviewNotAllowed("Only the assigned analyst can decide on this application.")
        reason = (comment or "").strip()
        if not approve and not reason:
            raise ReviewNotAllowed("Rejection requires a reason.")
        new_status = (
            LoanApplication.Status.APPROVED if approve else LoanApplication.Status.REJECTED
        )
        application.transition_to(new_status)
        if not approve:
            application.rejection_reason = reason
        application.decided_at = timezone.now()
        application.save()
    return application