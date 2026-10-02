from contract_tracker.invoices.invoice_extraction import INVOICE_SYSTEM_PROMPT, build_invoice_content
from contract_tracker.invoices.price_extraction import PRICE_SYSTEM_PROMPT, build_price_content
from tests.invoices.helpers import price_line, price_terms


def test_price_content_carries_the_contract() -> None:
    assert build_price_content("§ 2 Avgift").endswith("§ 2 Avgift")


def test_invoice_content_numbers_the_contract_lines_before_the_invoice() -> None:
    terms = price_terms([price_line(), price_line(amount="450.00", unit="hour")])
    content = build_invoice_content("Faktura 1001", terms)
    assert "Avtalsrad 0: Lokalvård — 14500.00 SEK per month" in content
    assert "Avtalsrad 1: Lokalvård — 450.00 SEK per hour" in content
    assert content.index("Avtalsrad 1") < content.index("Faktura 1001")


def test_invoice_content_says_when_the_contract_has_no_prices() -> None:
    assert "inga prisrader" in build_invoice_content("Faktura 1001", price_terms(lines=[]))


def test_prompts_forbid_calculation() -> None:
    assert "Never calculate" in PRICE_SYSTEM_PROMPT
    assert "Never calculate" in INVOICE_SYSTEM_PROMPT


def test_invoice_prompt_treats_another_billing_unit_as_uncertain() -> None:
    assert "bills a different unit" in INVOICE_SYSTEM_PROMPT


def test_price_prompt_routes_inexpressible_terms_to_ambiguities() -> None:
    assert "does not apply to every price line" in PRICE_SYSTEM_PROMPT
    assert "only including VAT" in PRICE_SYSTEM_PROMPT
    assert "changes on stated dates" in PRICE_SYSTEM_PROMPT
    assert "A fixed increase" in PRICE_SYSTEM_PROMPT
