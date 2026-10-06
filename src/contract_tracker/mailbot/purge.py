from datetime import datetime, timedelta

from contract_tracker.mailbot.mail_archive import MailArchive
from contract_tracker.mailbot.mail_source import NO_MESSAGE_ID_SUFFIX
from contract_tracker.mailbot.store import Store

RETENTION = timedelta(days=30)


def purge(store: Store, archive: MailArchive, now: datetime, confirm: bool) -> list[tuple[str, int]]:
    results = []
    for message_id in store.purgeable_messages((now - RETENTION).isoformat()):
        if message_id.endswith(NO_MESSAGE_ID_SUFFIX):
            # Gmail never saw this id, so only a person can find the customer's mail.
            results.append((message_id, 0))
        elif not confirm:
            results.append((message_id, archive.count_conversation(message_id)))
        else:
            # Mail first, and the row only once mail is really gone: a row without mail is a broken promise nobody sees.
            deleted = archive.delete_conversation(message_id)
            if deleted:
                store.delete_message(message_id)
            results.append((message_id, deleted))
    return results
