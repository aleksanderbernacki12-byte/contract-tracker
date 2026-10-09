from types import SimpleNamespace
from typing import Any, cast

import anthropic
import pytest
from pydantic import ValidationError

from contract_tracker.api_extraction import API_MODEL, ApiExtractor
from contract_tracker.extraction import ExtractionError, SenderContext
from contract_tracker.invoices.invoice_extraction import INVOICE_SYSTEM_PROMPT, InvoiceExtractor
from contract_tracker.invoices.price_extraction import PRICE_SYSTEM_PROMPT, PriceExtractor
from contract_tracker.invoices.price_models import InvoiceData, PriceTerms
from contract_tracker.models import ExtractedTerms
from tests.invoices.helpers import invoice, invoice_line, price_terms

SENDER = SenderContext("anna@exempelgarden.se", "Anna", "Mvh Anna")
TERMS = ExtractedTerms.model_validate({
    "counterparty_name": "Glans AB", "effective_date": "2026-01-01", "initial_term_months": 36,
    "notice_period": {"value": 3, "unit": "months"}, "auto_renews": True, "renewal_term_months": 12,
    "termination_clause_quote": "Q", "financial_milestones": [], "extension_option": None, "open_ended": False,
    "ambiguities": [], "notes": [], "extraction_confidence": 0.9,
})


class FakeMessages:
    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.kwargs: dict[str, Any] = {}

    def parse(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        if self.error is not None:
            raise self.error
        return self.response


def extractor_with(messages: FakeMessages) -> ApiExtractor:
    return ApiExtractor(cast(anthropic.Anthropic, SimpleNamespace(messages=messages)))


def test_parsed_output_is_returned_and_request_uses_opus_and_schema() -> None:
    messages = FakeMessages(SimpleNamespace(stop_reason="end_turn", parsed_output=TERMS))
    assert extractor_with(messages).extract("§ 4 Avtalstid", SENDER) == TERMS
    assert messages.kwargs["model"] == API_MODEL == "claude-opus-5-5"
    assert messages.kwargs["output_format"] is ExtractedTerms
    assert messages.kwargs["output_config"] == {"effort": "high"}
    assert "anna@exempelgarden.se" in messages.kwargs["messages"][0]["content"]


def test_refusal_becomes_extraction_error() -> None:
    messages = FakeMessages(SimpleNamespace(stop_reason="refusal", parsed_output=None))
    with pytest.raises(ExtractionError):
        extractor_with(messages).extract("text", SENDER)


def test_api_error_becomes_extraction_error() -> None:
    messages = FakeMessages(error=anthropic.APIConnectionError(request=cast(Any, None)))
    with pytest.raises(ExtractionError):
        extractor_with(messages).extract("text", SENDER)


def client_with(messages: FakeMessages) -> anthropic.Anthropic:
    return cast(anthropic.Anthropic, SimpleNamespace(messages=messages))


def test_price_extractor_with_a_client_sends_the_price_prompt_to_the_api() -> None:
    parsed = price_terms()
    messages = FakeMessages(SimpleNamespace(stop_reason="end_turn", parsed_output=parsed))
    assert PriceExtractor(client_with(messages)).extract("§ 2 Avgift") == parsed
    assert messages.kwargs["model"] == API_MODEL
    assert messages.kwargs["system"] == PRICE_SYSTEM_PROMPT
    assert messages.kwargs["output_format"] is PriceTerms
    assert messages.kwargs["messages"][0]["content"].endswith("§ 2 Avgift")


def test_invoice_extractor_with_a_client_sends_the_invoice_prompt_to_the_api() -> None:
    parsed = invoice([invoice_line("14500.00")])
    messages = FakeMessages(SimpleNamespace(stop_reason="end_turn", parsed_output=parsed))
    assert InvoiceExtractor(client_with(messages)).extract("Faktura 1001", price_terms()) == parsed
    assert messages.kwargs["system"] == INVOICE_SYSTEM_PROMPT
    assert messages.kwargs["output_format"] is InvoiceData
    assert "Faktura 1001" in messages.kwargs["messages"][0]["content"]


def test_price_extractor_api_refusal_becomes_extraction_error() -> None:
    messages = FakeMessages(SimpleNamespace(stop_reason="refusal", parsed_output=None))
    with pytest.raises(ExtractionError):
        PriceExtractor(client_with(messages)).extract("text")


def test_truncated_structured_output_becomes_extraction_error() -> None:
    messages = FakeMessages(error=ValidationError.from_exception_data("ExtractedTerms", []))
    with pytest.raises(ExtractionError):
        extractor_with(messages).extract("text", SENDER)
