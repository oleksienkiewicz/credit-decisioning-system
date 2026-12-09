from django import forms

from .models import LoanApplication
from .scoring_client import SCORING_FIELDS


class LoanApplicationForm(forms.ModelForm):
    """Application form: model input fields plus cross-field rules."""

    owns_car = forms.BooleanField(required=False, label="Owns a car")

    class Meta:
        model = LoanApplication
        fields = SCORING_FIELDS

    def clean(self):
        """Validate rules that span several fields."""
        cleaned_data = super().clean()

        income_type = cleaned_data.get("income_type")
        employment_years = cleaned_data.get("employment_years")
        goods_price = cleaned_data.get("goods_price")
        credit_amount = cleaned_data.get("credit_amount")

        IncomeType = LoanApplication.IncomeType
        requires_employment = {
            IncomeType.WORKING,
            IncomeType.COMMERCIAL_ASSOCIATE,
            IncomeType.STATE_SERVANT,
        }

        if income_type == IncomeType.PENSIONER and employment_years is not None:
            self.add_error("employment_years", "Pensioners should leave employment empty.")
        elif income_type in requires_employment and employment_years is None:
            self.add_error("employment_years", "Employment is required for this income type.")

        if goods_price is not None and credit_amount is not None and goods_price > credit_amount:
            self.add_error("goods_price", "Goods price cannot exceed the loan amount")

        return cleaned_data


class ManualDecisionForm(forms.Form):
    """Analyst decision: approve or reject; a rejection needs a reason."""

    DECISION_CHOICES = [("approve", "Approve"), ("reject", "Reject")]

    decision = forms.ChoiceField(choices=DECISION_CHOICES, widget=forms.RadioSelect)
    comment = forms.CharField(
        label="Reason",
        required=False,
        max_length=255,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def clean(self):
        """Require a reason when the analyst rejects."""
        cleaned_data = super().clean()
        decision = cleaned_data.get("decision")
        comment = (cleaned_data.get("comment") or "").strip()

        if decision == "reject" and not comment:
            self.add_error("comment", "A rejection needs a reason.")
        return cleaned_data
