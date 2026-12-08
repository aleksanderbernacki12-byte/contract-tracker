import argparse
import fcntl
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from contract_tracker.extraction import ClaudeCliExtractor, Extractor
from contract_tracker.mailbot.bot import Bot
from contract_tracker.mailbot.config import GMAIL_KEYCHAIN_SERVICE, MailbotConfig, keychain_secret, load_config
from contract_tracker.mailbot.health import Alert, Health, combined, health_path, notify_mac
from contract_tracker.mailbot.mail_archive import ImapMailArchive
from contract_tracker.mailbot.mail_sender import OutgoingMail, SmtpMailSender
from contract_tracker.mailbot.mail_source import ImapMailSource
from contract_tracker.mailbot.operator import approve, parse_overrides, reply_due
from contract_tracker.mailbot.purge import RETENTION, purge
from contract_tracker.mailbot.store import Store

logger = logging.getLogger("contract_tracker.mailbot")


def build_extractor(config: MailbotConfig) -> Extractor:
    if config.extractor == "api":
        from contract_tracker.api_extraction import build_api_extractor

        return build_api_extractor(config.login_address)
    return ClaudeCliExtractor()


def build_bot(config: MailbotConfig) -> Bot:
    password = keychain_secret(GMAIL_KEYCHAIN_SERVICE, config.login_address)
    store = Store(config.database_path)
    return Bot(
        config,
        ImapMailSource(config.login_address, password, config.imap_folder, store),
        build_extractor(config),
        SmtpMailSender(config.bot_address, config.login_address, password),
        store,
    )


def email_operator(config: MailbotConfig) -> Alert:
    def alert(title: str, body: str) -> None:
        # Looked up per alert: when the Gmail password is what is missing, this channel fails and the notification
        # still goes out.
        password = keychain_secret(GMAIL_KEYCHAIN_SERVICE, config.login_address)
        SmtpMailSender(config.bot_address, config.login_address, password).send(
            OutgoingMail(to=config.operator_address, subject=title, body=body)
        )
    return alert


def run_supervised(config: MailbotConfig) -> None:
    health = Health(health_path(config.database_path), combined(notify_mac, email_operator(config)))
    try:
        bot = build_bot(config)
    except Exception as error:
        # A start-up failure (missing Keychain entry, broken environment) is counted like a failed poll. Waiting one
        # poll interval before exiting keeps launchd's KeepAlive from restarting the bot every ten seconds.
        logger.exception("could not start the mailbot")
        health.failure(error)
        time.sleep(config.poll_interval_seconds)
        raise SystemExit(1) from error
    bot.run_forever(health)


def run_purge(config: MailbotConfig, confirm: bool) -> None:
    password = keychain_secret(GMAIL_KEYCHAIN_SERVICE, config.login_address)
    archive = ImapMailArchive(config.login_address, password, config.bot_address)
    # Same lock as Bot.run_once, so a purge never deletes rows the polling loop is writing.
    with open(f"{config.database_path}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        results = purge(Store(config.database_path), archive, datetime.now(timezone.utc), confirm)
    for message_id, mails in results:
        print(f"{message_id}  {f'{mails} mail(s)' if mails else 'not found in Gmail: row kept, delete by hand'}")
    verb = "Deleted" if confirm else "Would delete (run again with --confirm)"
    print(f"{verb}: {sum(1 for _, mails in results if mails)} conversation(s) answered over {RETENTION.days} days ago")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m contract_tracker.mailbot")
    parser.add_argument("--config", type=Path, default=Path("mailbot.toml"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="Poll the inbox forever")
    commands.add_parser("once", help="Poll the inbox once")
    commands.add_parser("list", help="Show contracts awaiting review")
    approve_parser = commands.add_parser("approve", help="Send invitations for a reviewed contract")
    approve_parser.add_argument("contract", help="Contract id, e.g. ct-12 or 12")
    approve_parser.add_argument("--set", action="append", default=[], metavar="FIELD=VALUE")
    purge_parser = commands.add_parser("purge", help="Delete conversations answered more than 30 days ago")
    purge_parser.add_argument("--confirm", action="store_true", help="Delete for real; without it, only list")
    arguments = parser.parse_args()

    config = load_config(arguments.config)
    if arguments.command == "run":
        run_supervised(config)
        return
    if arguments.command == "purge":
        run_purge(config, arguments.confirm)
        return
    bot = build_bot(config)
    if arguments.command == "once":
        bot.run_once()
    elif arguments.command == "list":
        for contract in bot.store.awaiting_review():
            print(f"ct-{contract.id}  {contract.sender_address}  {contract.subject}  reply by {reply_due(contract.created_at)}")
            for reason in contract.reasons:
                print(f"    - {reason}")
        for contract in bot.store.undelivered():
            print(f"ct-{contract.id}  {contract.sender_address}  {contract.subject}")
            print("    - delivery was cut off: run `approve` again without --set to send the rest")
    else:
        approve(bot, int(arguments.contract.removeprefix("ct-")), parse_overrides(arguments.set))
        print(f"Sent invitations for {arguments.contract}")


main()
