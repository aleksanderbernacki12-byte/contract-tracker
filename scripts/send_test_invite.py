"""Sends one test invitation so the operator can check Gmail and Outlook by eye."""
import argparse
from datetime import date
from pathlib import Path

from contract_tracker.date_engine import CalendarEvent
from contract_tracker.mailbot.config import GMAIL_KEYCHAIN_SERVICE, keychain_secret, load_config
from contract_tracker.mailbot.invites import build_invite
from contract_tracker.mailbot.mail_sender import OutgoingMail, SmtpMailSender


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("recipients", nargs="+")
    parser.add_argument("--config", type=Path, default=Path("mailbot.toml"))
    arguments = parser.parse_args()
    config = load_config(arguments.config)
    password = keychain_secret(GMAIL_KEYCHAIN_SERVICE, config.login_address)
    sender = SmtpMailSender(config.bot_address, config.login_address, password)
    event = CalendarEvent(
        date=date(2027, 3, 15), kind="deadline", title="TEST: sista dagen att säga upp avtal med Testbolaget AB"
    )
    for recipient in arguments.recipients:
        invite = build_invite(event, "test-invite", config.bot_address, recipient)
        sender.send(
            OutgoingMail(to=recipient, subject="Testinbjudan från avtalsbevakningen", body="Testinbjudan.", invite=invite)
        )
        print(f"Sent to {recipient}")


if __name__ == "__main__":
    main()
