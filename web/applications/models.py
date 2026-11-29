from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class LoanApplication(models.Model):
    """Loan application: applicant data, scoring result and status."""

    class Status(models.TextChoices):
        AUTO_APPROVED = "AUTO_APPROVED", "Auto approved"
        MANUAL_REVIEW = "MANUAL_REVIEW", "Manual review"
        AUTO_REJECTED = "AUTO_REJECTED", "Auto rejected"
        NOT_SCORED = "NOT_SCORED", "Not scored"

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
        "price of financed goods", max_digits=12, decimal_places=2, null=True,
        validators=[MinValueValidator(1)],
    )

    num_installments = models.PositiveSmallIntegerField(
        "number of installments", validators=[MinValueValidator(8), MaxValueValidator(46)]
    )
    age_years = models.PositiveSmallIntegerField(
        "age", validators=[MinValueValidator(20), MaxValueValidator(70)]
    )
    employment_years = models.FloatField(
        "years employed", null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(50)],
        help_text="Leave empty for pensioners.",
    )

    income_type = models.CharField("income source", max_length=32, choices=IncomeType.choices)
    education = models.CharField("education", max_length=64, choices=Education.choices)
    owns_car = models.BooleanField("owns a car", null=True)
    housing_type = models.CharField("housing", max_length=32, choices=HousingType.choices, null=True)

    ext_score_1 = models.FloatField(
        "external score 1", null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Credit bureau score from 0 to 1. Leave empty if unavailable.",
    )
    ext_score_2 = models.FloatField(
        "external score 2", null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Credit bureau score from 0 to 1. Leave empty if unavailable.",
    )
    ext_score_3 = models.FloatField(
        "external score 3", null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Credit bureau score from 0 to 1. Leave empty if unavailable.",
    )

    probability_of_default = models.FloatField("probability of default", null=True, blank=True)
    model_version = models.CharField("model version", max_length=32, blank=True)

    status = models.CharField("status", max_length=20, default=Status.NOT_SCORED, choices=Status.choices)
    created_at = models.DateTimeField("submitted", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Application #{self.pk} ({self.status})"