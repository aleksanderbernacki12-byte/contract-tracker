import re

GMAIL_AUTHSERV_ID = "mx.google.com"
COMMENT = re.compile(r"\([^)]*\)")


def domain_of(address: str) -> str:
    return address.rpartition("@")[2].strip().lower()


def aligned(domain: str, sender_domain: str) -> bool:
    # Relaxed alignment as DMARC applies it: the same domain, or one a subdomain of the other.
    return bool(domain) and (
        domain == sender_domain or domain.endswith("." + sender_domain) or sender_domain.endswith("." + domain)
    )


def is_authentic(results: str | None, sender_address: str, account_address: str) -> bool:
    """Checks the From address against the Authentication-Results line Gmail puts on top of every mail it receives.

    Gmail stamps only mail that arrives from outside, so a mail without the line was written in the bot's own
    account and is trusted only when it claims to come from that account.
    """
    if results is None:
        return sender_address == account_address.lower()
    authserv_id, _, clauses = COMMENT.sub("", results).partition(";")
    if authserv_id.strip().lower() != GMAIL_AUTHSERV_ID:
        return False
    sender_domain = domain_of(sender_address)
    for clause in clauses.split(";"):
        method, _, outcome = clause.strip().partition("=")
        result, *properties = outcome.split() or [""]
        if result.lower() != "pass":
            continue
        values = dict(item.partition("=")[::2] for item in properties)
        signed_by = {
            "dmarc": values.get("header.from", ""),
            "dkim": values.get("header.i") or values.get("header.d", ""),
            "spf": values.get("smtp.mailfrom", ""),
        }.get(method.strip().lower(), "")
        if aligned(domain_of(signed_by), sender_domain):
            return True
    return False
