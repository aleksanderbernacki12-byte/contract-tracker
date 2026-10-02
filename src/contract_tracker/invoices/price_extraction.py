from contract_tracker.extraction import run_claude_cli
from contract_tracker.invoices.price_models import PriceTerms

PRICE_SYSTEM_PROMPT = """You extract price terms from a Swedish or English B2B contract so that supplier invoices can be
checked against it. The supplier is the party that is paid under the contract and sends the invoices.

Rules:
- Extract only what the contract states. Never calculate prices, index values or dates.
- If a field is not stated, answer null. Never guess.
- price_lines are the recurring fees and agreed unit prices: monthly, quarterly or yearly fees, hourly rates,
  prices per item and one-off fees. Give each amount excluding VAT exactly as stated, written with a dot as the
  decimal separator and no thousands separator, for example 168000.00.
- unit is month, quarter or year for a fee per period, hour or item for a unit price, and one_off for a single
  payment.
- If an amendment changes a price or the indexation, use the amended terms.
- Every quote must be copied character for character from one contiguous passage of the contract. Do not join
  separate passages, paraphrase or fix typos.
- indexation is only for prices adjusted by a published index. series is SE_KPI for konsumentprisindex/KPI
  (1980=100), SE_KPIF for KPIF and OTHER for any other index.
- method is stepwise when each adjustment uses the change between two comparison months one year apart, and
  from_base when every adjustment compares with one fixed base month. base_year and base_month are only for
  from_base.
- comparison_month is the month whose index value an adjustment uses, and comparison_year_offset its year
  relative to the year of the adjustment. "Oktober året före justeringsåret" is month 10 with offset -1.
- first_adjustment_date is the first date prices change. Later adjustments are assumed to be yearly on the same
  day. If adjustments are not yearly, or the first adjustment date cannot be read from the contract, describe it
  in ambiguities.
- cap_percent and floor_percent limit each adjustment. "Dock högst 3 procent" is a cap of 3. "Priset ska inte
  sänkas" is a floor of 0.
- If the contract states a price or an indexation term inconsistently, or an index-linked price lacks its base
  or comparison month, describe it in ambiguities and lower extraction_confidence.
- If the indexation does not apply to every price line, or different lines use different index terms, describe
  it in ambiguities.
- If a price is stated per a unit other than those above, or only including VAT, do not convert it. Leave it out
  of price_lines and describe it in ambiguities.
- If a price changes on stated dates, such as one price for 2024 and another for 2025, describe it in
  ambiguities.
- A fixed increase, such as 3 percent per year, is not indexation. Describe it in ambiguities.
- Use ambiguities only for terms needed to check invoices: price amounts, units, currency and indexation. Use
  notes, at most three, for other matters that affect what may be invoiced, such as fees that are not priced.
- extraction_confidence is your honest probability that every field is correct.
- Write ambiguities and notes in Swedish, because they are shown to the customer."""


def build_price_content(contract_text: str) -> str:
    return f"=== AVTAL ===\n{contract_text}"


class PriceExtractor:
    def extract(self, contract_text: str) -> PriceTerms:
        return run_claude_cli(PRICE_SYSTEM_PROMPT, build_price_content(contract_text), PriceTerms)
