import time
from typing import Final

import anthropic
from pydantic import BaseModel, ValidationError

from contract_tracker.extraction import SYSTEM_PROMPT, ExtractionError, SenderContext, build_user_content
from contract_tracker.mailbot.config import ANTHROPIC_KEYCHAIN_SERVICE, keychain_secret
from contract_tracker.models import ExtractedTerms
from contract_tracker.usage_log import record_failure, record_from_api_usage, write_usage

API_MODEL = "claude-opus-5-5"
MAX_TOKENS = 16000
# Opus 5.5 defaults to medium; reading contract terms is the kind of work Anthropic advises at least high for.
# Not yet measured on the corpora through the API, which ran on the CLI.
API_EFFORT: Final = "high"


def run_claude_api[SchemaT: BaseModel](
    client: anthropic.Anthropic, system_prompt: str, user_content: str, schema: type[SchemaT]
) -> SchemaT:
    started = time.monotonic()
    try:
        response = client.messages.parse(
            model=API_MODEL,
            max_tokens=MAX_TOKENS,
            system=system_prompt,
            messages=[{"role": "user", "content": user_content}],
            output_format=schema,
            output_config={"effort": API_EFFORT},
        )
    except (anthropic.APIError, ValidationError) as error:
        write_usage(record_failure("api", schema.__name__, API_MODEL, f"{type(error).__name__}: {error}", _elapsed_ms(started)))
        raise ExtractionError(str(error)) from error
    parsed = response.parsed_output
    ok = response.stop_reason != "refusal" and parsed is not None
    write_usage(record_from_api_usage(
        getattr(response, "usage", None), schema.__name__, API_MODEL, _elapsed_ms(started), ok,
        None if ok else f"stop_reason={response.stop_reason}",
    ))
    if parsed is None or not ok:
        raise ExtractionError(f"no structured output, stop_reason={response.stop_reason}")
    return parsed


def _elapsed_ms(started: float) -> int:
    return round((time.monotonic() - started) * 1000)


class ApiExtractor:
    def __init__(self, client: anthropic.Anthropic) -> None:
        self.client = client

    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms:
        return run_claude_api(self.client, SYSTEM_PROMPT, build_user_content(contract_text, sender), ExtractedTerms)


def anthropic_client(account: str) -> anthropic.Anthropic:
    # The key lives in the Keychain under the bot's address, like the Gmail app password.
    return anthropic.Anthropic(api_key=keychain_secret(ANTHROPIC_KEYCHAIN_SERVICE, account))


def build_api_extractor(account: str) -> ApiExtractor:
    return ApiExtractor(anthropic_client(account))
