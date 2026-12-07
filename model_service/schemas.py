"""Request and response contracts of the scoring service."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

IncomeType = Literal["Working", "Commercial associate", "Pensioner", "State servant", "Other"]
Education = Literal[
    "Secondary / secondary special",
    "Higher education",
    "Incomplete higher",
    "Lower secondary",
    "Academic degree",
]

HousingType = Literal["House / apartment", "With parents", "Municipal apartment", "Rented apartment", "Other"]


class ScoreRequest(BaseModel):
    """Input of POST /score: one loan application in human units."""

    model_config = ConfigDict(extra="forbid")

    income: float = Field(gt=0)
    credit_amount: float = Field(gt=0)
    goods_price: float = Field(gt=0)
    num_installments: float = Field(ge=8, le=46)
    age_years: float = Field(ge=20, le=70)
    employment_years: float | None = Field(default=None, ge=0, le=50)
    income_type: IncomeType
    education: Education
    owns_car: bool
    housing_type: HousingType
    ext_score_1: float | None = Field(default=None, ge=0, le=1)
    ext_score_2: float | None = Field(default=None, ge=0, le=1)
    ext_score_3: float | None = Field(default=None, ge=0, le=1)

    @model_validator(mode="after")
    def check_goods_price(self):
        """Goods price cannot exceed the loan amount (cash loans in the training data)."""
        if self.goods_price > self.credit_amount:
            raise ValueError("Goods price cannot exceed the loan amount")     
        
        return self

class Reason(BaseModel):
    """One SHAP reason: a model feature and its contribution in log-odds (positive raises risk)."""

    feature: str
    impact: float

class ScoreResponse(BaseModel):
    """Output of POST /score."""

    probability_of_default: float = Field(ge=0, le=1)
    reasons: list[Reason]
    model_version: str


class HealthResponse(BaseModel):
    """Output of GET /health."""

    status: Literal["ok", "degraded"]
    model_loaded: bool
    model_version: str | None = None