from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator


class NoticePeriod(BaseModel):
    value: int = Field(gt=0)
    unit: Literal["days", "months"]


class FinancialMilestone(BaseModel):
    description: str
    due_date: date | None


class ExtractedTerms(BaseModel):
    """Schema sent to the model. Required fields are nullable without default so
    the model must answer null explicitly instead of guessing."""

    counterparty_name: str | None = Field(
        description="Legal name of the other party (not our own company)."
    )
    effective_date: date | None = Field(
        description="Date the contract term starts, which may differ from the signing date."
    )
    initial_term_months: int | None = Field(
        description="Length of the initial fixed term in months."
    )
    notice_period: NoticePeriod | None = Field(
        description=(
            "Notice required to terminate the contract at the end of a term, in the unit stated in the "
            "contract. Not notice for early termination or rescission."
        )
    )
    auto_renews: bool | None = Field(
        description="True if the contract renews automatically unless terminated."
    )
    renewal_term_months: int | None = Field(
        description="Length of each renewal period in months, if the contract auto-renews."
    )
    termination_clause_quote: str | None = Field(
        description="Verbatim quote of the clause governing term, renewal and termination."
    )
    financial_milestones: list[FinancialMilestone] = Field(
        description="Price indexations, payment milestones and similar financial commitments."
    )
    ambiguities: list[str] = Field(
        description=(
            "Each place where the contract is unclear or contradicts itself about start date, term, renewal "
            "or notice, quoting the conflicting clauses. Empty list if there is none."
        )
    )
    extraction_confidence: float = Field(
        ge=0, le=1, description="Your confidence that every extracted field is correct."
    )


class ContractTerms(BaseModel):
    counterparty_name: str
    effective_date: date
    initial_term_months: int = Field(gt=0)
    notice_period: NoticePeriod | None
    auto_renews: bool
    renewal_term_months: int | None = Field(gt=0)
    termination_clause_quote: str
    financial_milestones: list[FinancialMilestone]
    extraction_confidence: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def require_renewal_terms(self) -> Self:
        if self.auto_renews and (self.notice_period is None or self.renewal_term_months is None):
            raise ValueError("auto-renewing contract needs notice_period and renewal_term_months")
        return self
