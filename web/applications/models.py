from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from .explanations import describe_reasons


class InvalidTransition(Exception):
    """Raised when an application is moved to a status not allowed from its current one."""


class LoanApplication(models.Model):
    """Loan application: applicant data, scoring result, status and its allowed transitions."""

    class Status(models.TextChoices):
        NOT_SCORED = "NOT_SCORED", "Not scored"
        AUTO_APPROVED = "AUTO_APPROVED", "Auto approved"
        AUTO_REJECTED = "AUTO_REJECTED", "Auto rejected"
        MANUAL_REVIEW = "MANUAL_REVIEW", "Manual review"
        IN_REVIEW = "IN_REVIEW", "In review"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    ALLOWED_TRANSITIONS = {
        Status.NOT_SCORED: {Status.MANUAL_REVIEW, Status.AUTO_REJECTED, Status.AUTO_APPROVED},
        Status.AUTO_APPROVED: set(),
        Status.AUTO_REJECTED: set(),
        Status.MANUAL_REVIEW: {Status.IN_REVIEW},
        Status.IN_REVIEW: {Status.MANUAL_REVIEW, Status.APPROVED, Status.REJECTED},
        Status.APPROVED: set(),
        Status.REJECTED: set(),
    }

    class IncomeType(models.TextChoices):
        WORKING = "Working", "Working"
        COMMERCIAL_ASSOCIATE = "Commercial associate", "Commercial associate"
        PENSIONER = "Pensioner", "Pensioner"
        STATE_SERVANT = "State servant", "State servant"
        OTHER = "Other", "Other"

    class Education(models.TextChoices):
        SECONDARY = "Secondary / secondary special", "Secondary"
        HIGHER = "Higher education", "Higher"
        INCOMPLETE_HIGHER = "Incomplete higher", "Incomplete higher"
        LOWER_SECONDARY = "Lower secondary", "Lower secondary"
        ACADEMIC_DEGREE = "Academic degree", "Academic degree"

    class HousingType(models.TextChoices):
        HOUSE = "House / apartment", "House / apartment"
        WITH_PARENTS = "With parents", "With parents"
        MUNICIPAL = "Municipal apartment", "Municipal apartment"
        RENTED = "Rented apartment", "Rented apartment"
        OTHER = "Other", "Other"

    income = models.DecimalField(
        "income", max_digits=12, decimal_places=2, validators=[MinValueValidator(1)]
    )
    credit_amount = models.DecimalField(
        "loan amount", max_digits=12, decimal_places=2, validators=[MinValueValidator(1)]
    )
    goods_price = models.DecimalField(
        "price of financed goods",
        max_digits=12,
        decimal_places=2,
        null=True,
        validators=[MinValueValidator(1)],
    )

    num_installments = models.PositiveSmallIntegerField(
        "number of installments", validators=[MinValueValidator(8), MaxValueValidator(46)]
    )
    age_years = models.PositiveSmallIntegerField(
        "age", validators=[MinValueValidator(20), MaxValueValidator(70)]
    )
    employment_years = models.FloatField(
        "years employed",
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(50)],
        help_text="Leave empty for pensioners.",
    )

    income_type = models.CharField("income source", max_length=32, choices=IncomeType.choices)
    education = models.CharField("education", max_length=64, choices=Education.choices)
    owns_car = models.BooleanField("owns a car", null=True)
    housing_type = models.CharField(
        "housing", max_length=32, choices=HousingType.choices, null=True
    )

    ext_score_1 = models.FloatField(
        "external score 1",
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Credit bureau score from 0 to 1. Leave empty if unavailable.",
    )
    ext_score_2 = models.FloatField(
        "external score 2",
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Credit bureau score from 0 to 1. Leave empty if unavailable.",
    )
    ext_score_3 = models.FloatField(
        "external score 3",
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Credit bureau score from 0 to 1. Leave empty if unavailable.",
    )

    probability_of_default = models.FloatField("probability of default", null=True, blank=True)
    model_version = models.CharField("model version", max_length=32, blank=True)
    rejection_reason = models.CharField("rejection reason", max_length=255, blank=True, default="")
    reasons = models.JSONField("decision reasons", default=list, blank=True)

    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="applicant",
        on_delete=models.PROTECT,
        related_name="applications",
        null=True,
        blank=True,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="assigned analyst",
        on_delete=models.PROTECT,
        related_name="assigned_applications",
        null=True,
        blank=True,
    )
    decided_at = models.DateTimeField("decided at", null=True, blank=True)

    status = models.CharField(
        "status", max_length=20, default=Status.NOT_SCORED, choices=Status.choices
    )
    created_at = models.DateTimeField("submitted", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        permissions = [("review_application", "Can review loan applications")]

    def __str__(self):
        return f"Application #{self.pk} ({self.status})"

    def transition_to(self, new_status):
        """Change the status if the transition is allowed; saving is left to the caller."""
        allowed = self.ALLOWED_TRANSITIONS[self.status]
        if new_status not in allowed:
            raise InvalidTransition(
                f"Cannot move application #{self.pk} from {self.status} to {new_status}"
            )
        self.status = new_status

    def analyst_reasons(self):
        """Main factors behind the PD in both directions, for the analyst."""
        return describe_reasons(self.reasons)

    def customer_reasons(self):
        """Factors that raised the risk, shown to the customer after a rejection."""
        return describe_reasons(self.reasons, only_raising=True)
