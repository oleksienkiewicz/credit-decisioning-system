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