"""Application process: knock-out rule, scoring and decision."""

from .models import LoanApplication
from .scoring_client import score_application

# Decision bands from ml/thresholds.py (model v2, profit 8%, LGD 70%, 10% to analysts).
APPROVE_BELOW = 0.087
REJECT_ABOVE = 0.118

# Knock-out rule: the loan must be repaid before this age.
MAX_AGE_AT_MATURITY = 70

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

def submit_application(data):
    """Create an application from validated data, run the process and return it."""
    application = LoanApplication.objects.create(**data)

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
    application.model_version = result["model_version"]

    status = decide_status(pd_value)
    application.transition_to(status)
    if status == LoanApplication.Status.AUTO_REJECTED:
        application.rejection_reason = f"PD {pd_value:.4f} above threshold {REJECT_ABOVE}"

    application.save()
    return application