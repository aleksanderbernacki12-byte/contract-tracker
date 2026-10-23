from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from dateutil.relativedelta import relativedelta
from holidays.constants import DE_FACTO, PUBLIC
from holidays.countries.sweden import Sweden

from contract_tracker.models import ContractTerms, NoticePeriod


@dataclass(frozen=True)
class CalendarEvent:
    date: date
    kind: Literal["warning", "deadline", "option_deadline", "end"]
    title: str
    # Counted from the effective date (0 = initial term) so calendar UIDs stay stable as deadlines roll forward.
    period: int = 0


WARNING_DAYS = 14
UPCOMING_PERIODS = 2
# DE_FACTO adds midsommarafton, julafton and nyårsafton, which Swedish businesses treat as days off.
SWEDISH_DAYS_OFF = Sweden(categories=(PUBLIC, DE_FACTO))
OPTION_TITLES = {
    "us": "Last day to give notice of extending the agreement with {counterparty}",
    "counterparty": "Last day for {counterparty} to give notice of extending the agreement",
    "both": "Last day to extend the agreement with {counterparty} (both parties hold an option)",
}


def calendar_events(terms: ContractTerms, today: date) -> list[CalendarEvent]:
    counterparty = terms.counterparty_name
    if terms.open_ended:
        return open_ended_events(terms, today)

    assert terms.initial_term_months is not None
    if not terms.auto_renews:
        end = last_valid_day(terms.effective_date, terms.initial_term_months)
        end_event = CalendarEvent(date=end, kind="end", title=f"Agreement with {counterparty} expires")
        option = terms.extension_option
        if option is None:
            return [end_event]
        # Not rolled forward: once the option deadline passes we cannot know whether it was used.
        assert option.notice is not None
        option_deadline = previous_working_day(end - as_relativedelta(option.notice))
        title = OPTION_TITLES[option.holder].format(counterparty=counterparty)
        return [warning(option_deadline, title), CalendarEvent(option_deadline, "option_deadline", title), end_event]

    assert terms.notice_period is not None and terms.renewal_term_months is not None
    notice = as_relativedelta(terms.notice_period)

    def deadline_after(elapsed_months: int) -> date:
        return previous_working_day(last_valid_day(terms.effective_date, elapsed_months) - notice)

    if deadline_after(terms.initial_term_months) < terms.effective_date:
        raise ValueError("notice period is not shorter than the initial term")

    elapsed_months = terms.initial_term_months
    first_period = 0
    while deadline_after(elapsed_months) < today:
        elapsed_months += terms.renewal_term_months
        first_period += 1

    events: list[CalendarEvent] = []
    for period in range(first_period, first_period + UPCOMING_PERIODS):
        deadline = deadline_after(elapsed_months)
        elapsed_months += terms.renewal_term_months
        title = f"Last day to give notice on the agreement with {counterparty}"
        events.append(warning(deadline, title, period))
        events.append(CalendarEvent(date=deadline, kind="deadline", title=title, period=period))
    return events


def last_valid_day(effective_date: date, elapsed_months: int) -> date:
    # Anchored to effective_date so month-end clipping does not drift across periods.
    return effective_date + relativedelta(months=elapsed_months) - timedelta(days=1)


def previous_working_day(day: date) -> date:
    # Moving earlier, never later, keeps the deadline conservative.
    while not SWEDISH_DAYS_OFF.is_working_day(day):
        day -= timedelta(days=1)
    return day


def add_working_days(day: date, count: int) -> date:
    for _ in range(count):
        day += timedelta(days=1)
        while not SWEDISH_DAYS_OFF.is_working_day(day):
            day += timedelta(days=1)
    return day


def open_ended_events(terms: ContractTerms, today: date) -> list[CalendarEvent]:
    # After the minimum term the contract can be terminated any day, so there is no date to guard.
    if terms.initial_term_months is None:
        return []
    assert terms.notice_period is not None
    end = last_valid_day(terms.effective_date, terms.initial_term_months)
    deadline = previous_working_day(end - as_relativedelta(terms.notice_period))
    if deadline < terms.effective_date:
        raise ValueError("notice period is not shorter than the initial term")
    if deadline < today:
        return []
    title = f"Last day to give notice on the agreement with {terms.counterparty_name}"
    return [warning(deadline, title), CalendarEvent(date=deadline, kind="deadline", title=title)]


def as_relativedelta(notice: NoticePeriod) -> relativedelta:
    return relativedelta(months=notice.value) if notice.unit == "months" else relativedelta(days=notice.value)


def warning(deadline: date, deadline_title: str, period: int = 0) -> CalendarEvent:
    title = f"In {WARNING_DAYS} days: {deadline_title[0].lower()}{deadline_title[1:]}"
    return CalendarEvent(date=deadline - timedelta(days=WARNING_DAYS), kind="warning", title=title, period=period)
