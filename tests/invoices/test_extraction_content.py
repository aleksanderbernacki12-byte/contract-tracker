from contract_tracker.invoices.invoice_extraction import INVOICE_SYSTEM_PROMPT, build_invoice_content
from contract_tracker.invoices.price_extraction import PRICE_SYSTEM_PROMPT, build_price_content
from tests.invoices.helpers import FEE_QUOTE, price_line, price_terms

INVOICE_PROMPT = " ".join(INVOICE_SYSTEM_PROMPT.split())
PRICE_PROMPT = " ".join(PRICE_SYSTEM_PROMPT.split())


def test_price_content_carries_the_contract() -> None:
    assert build_price_content("§ 2 Avgift").endswith("§ 2 Avgift")


def test_invoice_content_numbers_the_contract_lines_before_the_invoice() -> None:
    terms = price_terms([price_line(), price_line(amount="450.00", unit="hour")])
    content = build_invoice_content("Faktura 1001", terms)
    assert "Contract line 0: Lokalvård — 14500.00 SEK per month" in content
    assert "Contract line 1: Lokalvård — 450.00 SEK per hour" in content
    assert FEE_QUOTE in content
    assert content.index("Contract line 1") < content.index("Faktura 1001")


def test_invoice_content_says_when_the_contract_has_no_prices() -> None:
    assert "no price lines" in build_invoice_content("Faktura 1001", price_terms(lines=[]))


def test_prompts_forbid_calculation() -> None:
    assert "Never calculate" in PRICE_SYSTEM_PROMPT
    assert "Never calculate" in INVOICE_SYSTEM_PROMPT


def test_invoice_prompt_treats_another_billing_unit_as_uncertain() -> None:
    assert "bills a different unit" in INVOICE_PROMPT


def test_price_prompt_routes_inexpressible_terms_to_ambiguities() -> None:
    assert "does not apply to every price line" in PRICE_PROMPT
    assert "only including VAT" in PRICE_PROMPT
    assert "from a later date" in PRICE_PROMPT
    assert "A fixed increase" in PRICE_PROMPT


def test_invoice_prompt_says_price_differences_are_not_a_reason_to_unmatch() -> None:
    assert "Match by what is charged, not by price" in INVOICE_PROMPT


def test_invoice_prompt_converts_named_periods_and_flags_credit_notes() -> None:
    assert "runs from its first" in INVOICE_PROMPT
    assert "credit note" in INVOICE_PROMPT


def test_price_prompt_requires_a_stated_year_for_the_first_adjustment() -> None:
    assert "with its" in PRICE_PROMPT and "årligen den 1 januari" in PRICE_PROMPT


def test_one_off_lines_are_labelled_as_one_off_amounts() -> None:
    content = build_invoice_content("Faktura", price_terms([price_line(amount="5000.00", unit="one_off")]))
    assert "5000.00 SEK one-off amount" in content


def test_price_prompt_covers_relative_base_months_unnamed_periods_and_unclear_caps() -> None:
    assert "under föregående kalenderår" in PRICE_PROMPT
    assert "is a comparison month" in PRICE_PROMPT
    assert "compares with the base month or with the previous adjustment" in PRICE_PROMPT
    assert "löpande räkning" in PRICE_PROMPT
    assert "Use ambiguities only for the cases above" in PRICE_PROMPT
    assert "other than the yearly index adjustment itself" in PRICE_PROMPT


def test_invoice_prompt_answers_null_for_relative_periods() -> None:
    assert "kommande kvartal" in INVOICE_PROMPT


def test_quote_with_a_line_break_is_rendered_on_one_line() -> None:
    content = build_invoice_content("Faktura", price_terms([price_line(quote="Avgiften är\n14 500 kronor")]))
    assert 'Contract text: "Avgiften är 14 500 kronor"' in content
