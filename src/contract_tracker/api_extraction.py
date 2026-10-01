import anthropic

from contract_tracker.extraction import SYSTEM_PROMPT, ExtractionError, SenderContext, build_user_content
from contract_tracker.mailbot.config import ANTHROPIC_KEYCHAIN_SERVICE, keychain_secret
from contract_tracker.models import ExtractedTerms

API_MODEL = "claude-opus-5-5"
MAX_TOKENS = 16000


class ApiExtractor:
    def __init__(self, client: anthropic.Anthropic) -> None:
        self.client = client

    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms:
        try:
            response = self.client.messages.parse(
                model=API_MODEL,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": build_user_content(contract_text, sender)}],
                output_format=ExtractedTerms,
            )
        except anthropic.APIError as error:
            raise ExtractionError(str(error)) from error
        if response.stop_reason == "refusal" or response.parsed_output is None:
            raise ExtractionError(f"no structured output, stop_reason={response.stop_reason}")
        return response.parsed_output


def build_api_extractor(account: str) -> ApiExtractor:
    # The key lives in the Keychain under the bot's address, like the Gmail app password.
    return ApiExtractor(anthropic.Anthropic(api_key=keychain_secret(ANTHROPIC_KEYCHAIN_SERVICE, account)))
