from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from contract_tracker.invoices.price_models import InvoiceData, PriceTerms

PRICE_TERMS: dict[str, Any] = {
    "supplier_name": "Städbolaget Glans AB",
    "supplier_org_number": "559900-0001",
    "price_lines": [{"description": "Lokalvård", "amount": "14500.00", "currency": "SEK", "unit": "month",
                     "quote": "Avgiften är 14 500 kronor per månad."}],
    "indexation": {"series": "SE_KPI", "index_name": "KPI (1980=100)", "method": "stepwise", "base_year": None,
                   "base_month": None, "comparison_month": 1, "comparison_year_offset": 0,
                   "first_adjustment_date": "2023-04-01", "cap_percent": "3", "floor_percent": "0",
                   "quote": "Avgiften justeras årligen."},
    "ambiguities": [],
    "notes": [],
    "extraction_confidence": 0.95,
}


def test_amounts_arrive_as_strings_and_become_decimals() -> None:
    terms = PriceTerms.model_validate(PRICE_TERMS)
    assert terms.price_lines[0].amount == Decimal("14500.00")
    assert terms.indexation is not None and terms.indexation.cap_percent == Decimal("3")


def test_schema_sends_amounts_as_strings() -> None:
    schema = PriceTerms.model_json_schema()
    amount = schema["$defs"]["PriceLine"]["properties"]["amount"]
    assert amount["type"] == "string"


def test_swedish_number_format_is_rejected() -> None:
    broken = {**PRICE_TERMS, "price_lines": [{**PRICE_TERMS["price_lines"][0], "amount": "14 500,00"}]}
    with pytest.raises(ValidationError):
        PriceTerms.model_validate(broken)


def test_invoice_lines_carry_the_proposed_contract_line() -> None:
    invoice = InvoiceData.model_validate({
        "supplier_name": "Städbolaget Glans AB", "supplier_org_number": None, "invoice_number": "1001",
        "invoice_date": "2026-03-01", "period_start": "2026-03-01", "period_end": "2026-03-31", "currency": "SEK",
        "lines": [{"description": "Städning mars", "quantity": None, "unit_price": None, "amount": "14935.00",
                   "contract_line": 0, "match_certain": True}],
        "ambiguities": [], "extraction_confidence": 0.9,
    })
    assert invoice.lines[0].amount == Decimal("14935.00")
    assert invoice.lines[0].contract_line == 0
