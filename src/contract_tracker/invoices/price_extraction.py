import anthropic

from contract_tracker.api_extraction import run_claude_api
from contract_tracker.extraction import run_claude_cli
from contract_tracker.invoices.price_models import PriceTerms

PRICE_SYSTEM_PROMPT = """You extract price terms from a Swedish or English B2B contract so that supplier invoices can be
checked against it. The supplier is the party that is paid under the contract and sends the invoices.

Rules:
- Extract only what the contract states. Never calculate prices, index values or dates.
- If a field is not stated, answer null. Never guess.
- price_lines are the recurring fees and agreed unit prices: monthly, quarterly or yearly fees, hourly rates,
  prices per item and one-off fees. Give each amount exactly as stated, written with a dot as the decimal
  separator and no thousands separator, for example 168000.00.
- Prices are taken as excluding VAT unless the contract says they include VAT. If a price is stated only
  including VAT, do not convert it. Leave it out of price_lines and describe it in ambiguities.
- unit is month, quarter or year for a fee per period, hour or item for a unit price, and one_off for a single
  payment. If a price is stated per a unit other than those, or per item and period such as per user and month
  or per licence and year, do not convert it. Leave it out of price_lines and describe it in ambiguities.
- Every quote must be copied character for character from one contiguous passage of the contract. Do not join
  separate passages, paraphrase or fix typos.
- An amendment that replaces a price or the indexation from the contract start is not a conflict: use the
  amended terms. If an amendment or the contract changes a price or the indexation from a later date, other
  than the yearly index adjustment itself, such as one price for 2024 and another for 2025, describe it in
  ambiguities.
- indexation is only for prices adjusted by a published index. series is SE_KPI only for SCB's KPI (totalindex,
  1980=100 or 2020=100) and SE_KPIF only for KPIF itself. KPIF-XE, KPIX, KPI-KS, nettoprisindex, HIKP/HICP,
  AKI, entreprenadindex and any foreign index are OTHER. English "CPI" is SE_KPI only when the contract ties it
  to Sweden or Statistics Sweden (SCB).
- method is stepwise when each adjustment uses the change between two comparison months one year apart, and
  from_base when every adjustment compares with one fixed base month.
- base_year and base_month are the base month as the contract states it ("basmånad", "basindex"), for either
  method. Answer null when none is stated or when it is described by an event, such as the month of signing.
- A base month stated relative to the adjustment, such as "oktober föregående år som basmånad", is a comparison
  month, not base_year and base_month. Do not infer the comparison month from the base month.
- comparison_month is the month whose index value an adjustment uses, and comparison_year_offset its year
  relative to the year of the adjustment. "Oktober året före justeringsåret" is month 10 with offset -1. If only
  a month is named, such as "KPI för oktober", it is the latest such month before the adjustment: offset -1 when
  that month is the adjustment month or later in the year, otherwise 0. If the comparison month is described by
  publication, such as "senast publicerade KPI", answer null for comparison_month and comparison_year_offset and
  describe it in ambiguities.
  If the index change is described by a period without named months, such as "under föregående kalenderår"
  or "den senaste tolvmånadersperioden", answer null for comparison_month and comparison_year_offset and
  describe it in ambiguities.
- first_adjustment_date is the first date prices change, given only when the contract states that date with its
  year. Later adjustments are assumed to be yearly on the same day. If the contract states only a recurring day,
  such as "årligen den 1 januari", or a date counted from the start or another event, answer null and describe
  it in ambiguities. If adjustments are not yearly, describe it in ambiguities.
- cap_percent and floor_percent limit each adjustment. "Dock högst 3 procent" and "capped at 3 %" are a cap of 3.
  "Priset ska inte sänkas" and "shall not be reduced" are a floor of 0.
  If a cap or floor applies and the contract does not say whether each adjustment compares with the base month
  or with the previous adjustment, describe it in ambiguities.
- If any part of a price or indexation term cannot be expressed in these fields, describe it in ambiguities.
  Examples are a cap or floor that is not a fixed percentage per adjustment, "KPI plus 2 procentenheter", only
  part of the index change, a threshold before prices change, indexation of only part of a price, and indexation
  that does not apply to every price line. A fixed increase, such as 3 percent per year, is not indexation and is
  also an ambiguity.
- A right for the supplier to change prices other than by the index, a discount, and tiered or volume prices are
  ambiguities.
- If the contract states a price or an indexation term inconsistently, describe it in ambiguities and lower
  extraction_confidence.
- These are not ambiguities: payment terms, late payment interest, invoice fees, expenses charged at cost, work
  or goods priced by the supplier's price list or on account (löpande räkning), and prices that do not mention
  VAT. Use notes, at most three, for the most important of those matters. Matters you put in notes do not make
  the fields less certain.
- Use ambiguities only for the cases above or when the contract leaves price amounts, units, currency or
  indexation unclear or contradictory.
- extraction_confidence is your honest probability that every field is correct.
- Write ambiguities and notes in English, because they are shown to the customer."""


def build_price_content(contract_text: str) -> str:
    return f"=== CONTRACT ===\n{contract_text}"


class PriceExtractor:
    def __init__(self, client: anthropic.Anthropic | None = None) -> None:
        # Without a client it runs on the Claude Code subscription, which is only for synthetic test documents.
        self.client = client

    def extract(self, contract_text: str) -> PriceTerms:
        content = build_price_content(contract_text)
        if self.client is None:
            return run_claude_cli(PRICE_SYSTEM_PROMPT, content, PriceTerms)
        return run_claude_api(self.client, PRICE_SYSTEM_PROMPT, content, PriceTerms)
