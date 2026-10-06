from pathlib import Path

import pytest

from contract_tracker.mailbot.config import is_allowed, load_config

EXAMPLE = """
bot_address = "bot@example.com"
operator_address = "operator@example.com"
allowed_senders = ["anna@kund.se", "@exempelgarden.se"]
extractor = "cli"
database_path = "mailbot.sqlite3"
poll_interval_seconds = 60
"""


def test_load_config_reads_all_fields(tmp_path: Path) -> None:
    path = tmp_path / "mailbot.toml"
    path.write_text(EXAMPLE)
    config = load_config(path)
    assert config.bot_address == "bot@example.com"
    assert config.allowed_senders == ("anna@kund.se", "@exempelgarden.se")
    assert config.extractor == "cli"
    assert config.database_path == tmp_path / "mailbot.sqlite3"


def test_exact_address_is_allowed_case_insensitively() -> None:
    assert is_allowed("Anna@Kund.se", ("anna@kund.se",))


def test_domain_entry_allows_every_address_on_that_domain() -> None:
    assert is_allowed("per@exempelgarden.se", ("@exempelgarden.se",))


def test_subdomain_is_not_allowed_by_domain_entry() -> None:
    assert not is_allowed("per@evil-exempelgarden.se", ("@exempelgarden.se",))


def test_unknown_sender_is_not_allowed() -> None:
    assert not is_allowed("stranger@gmail.com", ("anna@kund.se", "@exempelgarden.se"))


def test_login_address_and_folder_default_to_bot_address_and_inbox(tmp_path: Path) -> None:
    path = tmp_path / "mailbot.toml"
    path.write_text(EXAMPLE)
    config = load_config(path)
    assert config.login_address == "bot@example.com"
    assert config.imap_folder == "INBOX"


def test_plus_alias_logs_in_to_the_base_account(tmp_path: Path) -> None:
    path = tmp_path / "mailbot.toml"
    path.write_text(
        EXAMPLE.replace('"bot@example.com"', '"bot+avtal@example.com"')
        + 'login_address = "bot@example.com"\nimap_folder = "Avtal"\n'
    )
    config = load_config(path)
    assert config.bot_address == "bot+avtal@example.com"
    assert config.login_address == "bot@example.com"
    assert config.imap_folder == "Avtal"


def test_pilot_is_off_by_default(tmp_path: Path) -> None:
    path = tmp_path / "mailbot.toml"
    path.write_text(EXAMPLE)
    assert load_config(path).pilot is False


def test_pilot_with_the_api_is_accepted(tmp_path: Path) -> None:
    path = tmp_path / "mailbot.toml"
    path.write_text(EXAMPLE.replace('extractor = "cli"', 'extractor = "api"') + "pilot = true\n")
    assert load_config(path).pilot is True


def test_pilot_refuses_the_subscription_extractor(tmp_path: Path) -> None:
    path = tmp_path / "mailbot.toml"
    path.write_text(EXAMPLE + "pilot = true\n")
    with pytest.raises(ValueError, match="pilot"):
        load_config(path)
