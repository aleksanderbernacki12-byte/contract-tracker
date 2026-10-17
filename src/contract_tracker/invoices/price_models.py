from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, WithJsonSchema

# Sent to the model as strings so amounts never pass through binary floating point.
Money = Annotated[
    Decimal,
    WithJsonSchema({"type": "string", "description": "Decimal number with a dot and no thousands separator, e.g. 4200.00"}),
]
Percent = Annotated[
    Decimal,
    WithJsonSchema({"type": "string", "description": "Percentage as a decimal number with a dot, e.g. 3 or 2.5"}),
]
PriceUnit = Literal["month", "quarter", "year", "hour", "item", "one_off"]
IndexSeries = Literal["SE_KPI", "SE_KPIF", "OTHER"]


class PriceLine(BaseModel):
    description: str = Field(description="What the price is for, as named in the contract.")
    amount: Money = Field(description="Price exactly as stated. Prices are taken as excluding VAT.")
    currency: str = Field(description="ISO 4217 currency code, e.g. SEK or EUR.")
    unit: PriceUnit = Field(
        description="month, quarter or year for fixed fees; hour or item for unit prices; one_off for single payments."
    )
    quote: str = Field(description="Verbatim quote of the passage that states this price.")


class Indexation(BaseModel):
    series: IndexSeries = Field(
        description="SE_KPI for the Swedish consumer price index KPI (1980=100), SE_KPIF for KPIF, OTHER for any other index."
    )
    index_name: str = Field(description="The index as the contract names it.")
    method: Literal["stepwise", "from_base"] = Field(
        description=(
            "stepwise when each adjustment uses the change between two comparison months one year apart; "
            "from_base when every adjustment compares with one fixed base month."
        )
    )
    base_year: int | None = Field(description="Year of the base month as the contract states it, for either method. Null if none is stated.")
    base_month: int | None = Field(ge=1, le=12, description="Base month (1-12) as the contract states it, for either method. Null if none is stated.")
    comparison_month: int | None = Field(ge=1, le=12, description="Month (1-12) whose index value an adjustment uses.")
    comparison_year_offset: int | None = Field(
        description="Year of the comparison month relative to the year of the adjustment, e.g. -1 for the year before."
    )
    first_adjustment_date: date | None = Field(description="First date prices change, only when the contract states it with its year. Later adjustments are yearly.")
    cap_percent: Percent | None = Field(description="Largest increase per adjustment in percent. Null if none.")
    floor_percent: Percent | None = Field(
        description="Smallest change per adjustment in percent; 0 when prices may not fall. Null if none."
    )
    quote: str = Field(description="Verbatim quote of the indexation clause.")


class PriceTerms(BaseModel):
    """Schema sent to the model. Required fields are nullable without default so the model must answer null
    explicitly instead of guessing."""

    supplier_name: str | None = Field(description="Legal name of the party that is paid and sends the invoices.")
    supplier_org_number: str | None = Field(description="The supplier's organisation or company number as written.")
    price_lines: list[PriceLine] = Field(description="Recurring fees and agreed unit prices. Empty if none are stated.")
    indexation: Indexation | None = Field(description="Price adjustment by a published index. Null if none.")
    ambiguities: list[str] = Field(
        description="Price terms needed to check invoices that the contract leaves unclear, contradictory or not expressible in these fields, in English."
    )
    notes: list[str] = Field(description="At most three short notes in English on matters that are not ambiguities, such as payment terms.")
    extraction_confidence: float = Field(ge=0, le=1, description="Your confidence that every field is correct.")


class InvoiceLine(BaseModel):
    description: str = Field(description="The line text on the invoice.")
    quantity: Money | None = Field(description="Quantity as stated, e.g. hours. Null if not stated.")
    unit_price: Money | None = Field(description="Price per unit excluding VAT as stated. Null if not stated.")
    amount: Money = Field(description="Line total excluding VAT as stated.")
    contract_line: int | None = Field(
        description="The number N of the 'Avtalsrad N' this invoice line charges for. Null only if no price line could cover it."
    )
    match_certain: bool = Field(description="False if more than one price line could fit, if you are unsure, if you answer null but a price line might cover it, or if the line bills a different unit than the price line.")


class InvoiceData(BaseModel):
    supplier_name: str | None = Field(description="Legal name of the invoice issuer.")
    supplier_org_number: str | None = Field(description="The issuer's organisation or company number as written.")
    invoice_number: str | None
    invoice_date: date | None
    period_start: date | None = Field(description="First day of the service period the invoice charges for.")
    period_end: date | None = Field(description="Last day of the service period the invoice charges for.")
    currency: str | None = Field(description="ISO 4217 currency code of the invoice amounts.")
    lines: list[InvoiceLine] = Field(description="Charged lines, without VAT, rounding or total lines.")
    ambiguities: list[str] = Field(
        description="Places where the invoice leaves the period, amounts or supplier unclear or contradictory, in English."
    )
    extraction_confidence: float = Field(ge=0, le=1, description="Your confidence that every field is correct.")
