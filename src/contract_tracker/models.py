from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator


class NoticePeriod(BaseModel):
    value: int = Field(gt=0)
    unit: Literal["days", "months"]


class FinancialMilestone(BaseModel):
    description: str
    due_date: date | None


class ExtensionOption(BaseModel):
    holder: Literal["us", "counterparty", "both"] = Field(
        description="Who may choose to extend: our company, the counterparty, or either party."
    )
    extension_months: int | None = Field(
        description="Length of one extension in months. Null if not stated or given as a range."
    )
    notice: NoticePeriod | None = Field(
        description="How long before the end of the term the extension must be notified. Null if not stated."
    )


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
    extension_option: ExtensionOption | None = Field(
        description=(
            "A right for one party to extend a fixed-term contract by notifying the other party. This is not "
            "automatic renewal. Null if there is no such option."
        )
    )
    open_ended: bool | None = Field(
        description=(
            "True if the contract, after its initial minimum term if any, runs until further notice and can be "
            "terminated at any time with the notice period. False if it only ends at the end of fixed terms or "
            "renewal periods."
        )
    )
    ambiguities: list[str] = Field(
        description=(
            "Places where the contract leaves the start date, initial term, renewal, notice period or extension "
            "option unclear, missing, calculated from an event date, or stated differently in different clauses. "
            "Quote the clauses. Empty list if there is none."
        )
    )
    notes: list[str] = Field(
        description=(
            "At most three short reservations that do not make the deadlines uncertain, such as a right to "
            "terminate early on an event, missing appendices, or a stated date that a later event could change. "
            "Never restate extracted terms, the parties or the sender. Empty list if there is nothing to add."
        )
    )
    extraction_confidence: float = Field(
        ge=0, le=1, description="Your confidence that every extracted field is correct."
    )


class ContractTerms(BaseModel):
    counterparty_name: str
    effective_date: date
    initial_term_months: int | None = Field(gt=0)
    notice_period: NoticePeriod | None
    auto_renews: bool
    renewal_term_months: int | None = Field(gt=0)
    termination_clause_quote: str
    financial_milestones: list[FinancialMilestone]
    extension_option: ExtensionOption | None
    open_ended: bool
    extraction_confidence: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def require_renewal_terms(self) -> Self:
        if self.auto_renews and (self.notice_period is None or self.renewal_term_months is None):
            raise ValueError("auto-renewing contract needs notice_period and renewal_term_months")
        if self.open_ended:
            if self.auto_renews or self.extension_option is not None:
                raise ValueError("an open-ended contract cannot also renew automatically or have an extension option")
            if self.initial_term_months is not None and self.notice_period is None:
                raise ValueError("open-ended contract with a minimum term needs notice_period")
        elif self.initial_term_months is None:
            raise ValueError("a contract that is not open-ended needs initial_term_months")
        if self.extension_option is not None:
            if self.auto_renews:
                raise ValueError("a contract cannot both renew automatically and have an extension option")
            if self.extension_option.notice is None:
                raise ValueError("extension option needs a notice period to give a deadline")
        return self
