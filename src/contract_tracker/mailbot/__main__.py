import argparse
from pathlib import Path

from contract_tracker.extraction import ClaudeCliExtractor, Extractor
from contract_tracker.mailbot.bot import Bot
from contract_tracker.mailbot.config import GMAIL_KEYCHAIN_SERVICE, MailbotConfig, keychain_secret, load_config
from contract_tracker.mailbot.mail_sender import SmtpMailSender
from contract_tracker.mailbot.mail_source import ImapMailSource
from contract_tracker.mailbot.operator import approve, parse_overrides
from contract_tracker.mailbot.store import Store


def build_extractor(config: MailbotConfig) -> Extractor:
    if config.extractor == "api":
        from contract_tracker.api_extraction import build_api_extractor

        return build_api_extractor(config.login_address)
    return ClaudeCliExtractor()


def build_bot(config: MailbotConfig) -> Bot:
    password = keychain_secret(GMAIL_KEYCHAIN_SERVICE, config.login_address)
    return Bot(
        config,
        ImapMailSource(config.login_address, password, config.imap_folder),
        build_extractor(config),
        SmtpMailSender(config.bot_address, config.login_address, password),
        Store(config.database_path),
    )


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
    arguments = parser.parse_args()

    bot = build_bot(load_config(arguments.config))
    if arguments.command == "run":
        bot.run_forever()
    elif arguments.command == "once":
        bot.run_once()
    elif arguments.command == "list":
        for contract in bot.store.awaiting_review():
            print(f"ct-{contract.id}  {contract.sender_address}  {contract.subject}")
            for reason in contract.reasons:
                print(f"    - {reason}")
    else:
        approve(bot, int(arguments.contract.removeprefix("ct-")), parse_overrides(arguments.set))
        print(f"Sent invitations for {arguments.contract}")


main()
