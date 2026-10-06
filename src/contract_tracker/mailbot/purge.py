from datetime import datetime, timedelta

from contract_tracker.mailbot.mail_archive import MailArchive
from contract_tracker.mailbot.store import Store

RETENTION = timedelta(days=30)


def purge(store: Store, archive: MailArchive, now: datetime, confirm: bool) -> list[str]:
    message_ids = store.purgeable_messages((now - RETENTION).isoformat())
    if confirm:
        for message_id in message_ids:
            # Mail first: if Gmail fails, the row survives and the next run tries again.
            archive.delete_conversation(message_id)
            store.delete_message(message_id)
    return message_ids
