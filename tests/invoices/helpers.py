from datetime import date
from decimal import Decimal
from typing import Any

from contract_tracker.invoices.price_models import Indexation, InvoiceData, InvoiceLine, PriceLine, PriceTerms
from contract_tracker.models import ContractTerms, NoticePeriod

FEE_QUOTE = "Avgiften är 14 500 kronor per månad exklusive moms."
INDEX_QUOTE = "Avgiften justeras årligen med förändringen av KPI."


class FakeIndex:
    def __init__(self, values: dict[tuple[int, int], str]) -> None:
        self.values = {key: Decimal(value) for key, value in values.items()}

    def value(self, series: str, year: int, month: int) -> Decimal | None:
        return self.values.get((year, month)) if series == "SE_KPI" else None

    def has_series(self, series: str) -> bool:
        return series == "SE_KPI"


def price_line(amount: str = "14500.00", unit: str = "month", currency: str = "SEK", quote: str = FEE_QUOTE) -> PriceLine:
    return PriceLine.model_validate(
        {"description": "Lokalvård", "amount": amount, "currency": currency, "unit": unit, "quote": quote}
    )


def indexation(**overrides: Any) -> Indexation:
    assert set(overrides) <= Indexation.model_fields.keys()
    values: dict[str, Any] = {
        "series": "SE_KPI", "index_name": "KPI (1980=100)", "method": "stepwise", "base_year": None,
        "base_month": None, "comparison_month": 10, "comparison_year_offset": -1,
        "first_adjustment_date": date(2025, 1, 1), "cap_percent": None, "floor_percent": None,
        "quote": INDEX_QUOTE,
    }
    return Indexation.model_validate({**values, **overrides})


def price_terms(lines: list[PriceLine] | None = None, index: Indexation | None = None, **overrides: Any) -> PriceTerms:
    assert set(overrides) <= PriceTerms.model_fields.keys()
    values: dict[str, Any] = {
        "supplier_name": "Städbolaget Glans AB", "supplier_org_number": "559900-0001",
        "price_lines": [price_line()] if lines is None else lines, "indexation": index,
        "ambiguities": [], "notes": [], "extraction_confidence": 0.95,
    }
    return PriceTerms.model_validate({**values, **overrides})


def invoice_line(amount: str, contract_line: int | None = 0, quantity: str | None = None,
                 unit_price: str | None = None, certain: bool = True) -> InvoiceLine:
    return InvoiceLine.model_validate({
        "description": "Städning", "quantity": quantity, "unit_price": unit_price, "amount": amount,
        "contract_line": contract_line, "match_certain": certain,
    })


def invoice(lines: list[InvoiceLine], start: date | None = date(2026, 3, 1), end: date | None = date(2026, 3, 31),
            **overrides: Any) -> InvoiceData:
    assert set(overrides) <= InvoiceData.model_fields.keys()
    values: dict[str, Any] = {
        "supplier_name": "Städbolaget Glans AB", "supplier_org_number": "559900-0001", "invoice_number": "1001",
        "invoice_date": date(2026, 3, 1), "period_start": start, "period_end": end, "currency": "SEK",
        "lines": lines, "ambiguities": [], "extraction_confidence": 0.95,
    }
    return InvoiceData.model_validate({**values, **overrides})


def contract_terms(**overrides: Any) -> ContractTerms:
    assert set(overrides) <= ContractTerms.model_fields.keys()
    values: dict[str, Any] = {
        "counterparty_name": "Städbolaget Glans AB", "effective_date": date(2024, 1, 1), "initial_term_months": 36,
        "notice_period": NoticePeriod(value=3, unit="months"), "auto_renews": True, "renewal_term_months": 12,
        "termination_clause_quote": "Q", "financial_milestones": [], "extension_option": None, "open_ended": False,
        "extraction_confidence": 0.95,
    }
    return ContractTerms.model_validate({**values, **overrides})
