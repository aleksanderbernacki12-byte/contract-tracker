from contract_tracker.mailbot.sender_auth import is_authentic

PASS_ALL = (
    "mx.google.com; dkim=pass header.i=@kund.se header.s=s1 header.b=abc; "
    "spf=pass (google.com: domain of anna@kund.se designates 1.2.3.4 as permitted sender) smtp.mailfrom=anna@kund.se; "
    "dmarc=pass (p=NONE sp=NONE dis=NONE) header.from=kund.se"
)


def test_dmarc_pass_is_authentic() -> None:
    assert is_authentic(PASS_ALL, "anna@kund.se", "bot@example.com")


def test_aligned_dkim_without_a_dmarc_record_is_authentic() -> None:
    results = "mx.google.com; dkim=pass header.i=@mail.kund.se; spf=neutral smtp.mailfrom=x@other.se"
    assert is_authentic(results, "anna@kund.se", "bot@example.com")


def test_aligned_spf_without_dkim_is_authentic() -> None:
    assert is_authentic("mx.google.com; spf=pass smtp.mailfrom=anna@kund.se", "anna@kund.se", "bot@example.com")


def test_a_forged_sender_is_not_authentic() -> None:
    results = (
        "mx.google.com; dkim=pass header.i=@attacker.example; spf=pass smtp.mailfrom=x@attacker.example; "
        "dmarc=fail (p=NONE) header.from=kund.se"
    )
    assert not is_authentic(results, "anna@kund.se", "bot@example.com")


def test_a_lookalike_domain_is_not_aligned() -> None:
    assert not is_authentic("mx.google.com; dkim=pass header.i=@notkund.se", "anna@kund.se", "bot@example.com")


def test_results_written_by_someone_other_than_gmail_are_ignored() -> None:
    assert not is_authentic("evil.example; dmarc=pass header.from=kund.se", "anna@kund.se", "bot@example.com")


def test_mail_without_results_is_trusted_only_from_the_account_itself() -> None:
    assert is_authentic(None, "bot@example.com", "bot@example.com")
    assert not is_authentic(None, "anna@kund.se", "bot@example.com")
