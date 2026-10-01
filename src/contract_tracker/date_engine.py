from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from dateutil.relativedelta import relativedelta
from holidays.constants import DE_FACTO, PUBLIC
from holidays.countries.sweden import Sweden

from contract_tracker.models import ContractTerms


@dataclass(frozen=True)
class CalendarEvent:
    date: date
    kind: Literal["warning", "deadline", "end"]
    title: str


WARNING_DAYS = 14
UPCOMING_PERIODS = 2
# DE_FACTO adds midsommarafton, julafton and nyårsafton, which Swedish businesses treat as days off.
SWEDISH_DAYS_OFF = Sweden(categories=(PUBLIC, DE_FACTO))


def calendar_events(terms: ContractTerms, today: date) -> list[CalendarEvent]:
    counterparty = terms.counterparty_name
    if not terms.auto_renews:
        end = last_valid_day(terms.effective_date, terms.initial_term_months)
        return [CalendarEvent(date=end, kind="end", title=f"Avtal med {counterparty} löper ut")]

    assert terms.notice_period is not None and terms.renewal_term_months is not None
    notice = (
        relativedelta(months=terms.notice_period.value)
        if terms.notice_period.unit == "months"
        else relativedelta(days=terms.notice_period.value)
    )

    def deadline_after(elapsed_months: int) -> date:
        return previous_working_day(last_valid_day(terms.effective_date, elapsed_months) - notice)

    if deadline_after(terms.initial_term_months) < terms.effective_date:
        raise ValueError("notice period is not shorter than the initial term")

    elapsed_months = terms.initial_term_months
    while deadline_after(elapsed_months) < today:
        elapsed_months += terms.renewal_term_months

    events: list[CalendarEvent] = []
    for _ in range(UPCOMING_PERIODS):
        deadline = deadline_after(elapsed_months)
        elapsed_months += terms.renewal_term_months
        events.append(
            CalendarEvent(
                date=deadline - timedelta(days=WARNING_DAYS),
                kind="warning",
                title=f"Om {WARNING_DAYS} dagar: sista dagen att säga upp avtal med {counterparty}",
            )
        )
        events.append(
            CalendarEvent(
                date=deadline,
                kind="deadline",
                title=f"Sista dagen att säga upp avtal med {counterparty}",
            )
        )
    return events


def last_valid_day(effective_date: date, elapsed_months: int) -> date:
    # Anchored to effective_date so month-end clipping does not drift across periods.
    return effective_date + relativedelta(months=elapsed_months) - timedelta(days=1)


def previous_working_day(day: date) -> date:
    # Moving earlier, never later, keeps the deadline conservative.
    while not SWEDISH_DAYS_OFF.is_working_day(day):
        day -= timedelta(days=1)
    return day
