# Pilot launch blockers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make three promises on the Security page true in code:
- customer documents go through the Anthropic API
- a person reviews every answer during the pilot
- conversations are deleted 30 days after the reply

**Architecture:**
- **API for customer documents.**
  - A generic `run_claude_api` call in `api_extraction.py` serves the contract, price and invoice extractors.
  - The price and invoice extractors take an optional Anthropic client. Without one, they keep using the Claude Code CLI, for the synthetic-corpus scripts.
  - The concierge invoice CLI always uses the API.
- **Pilot mode in the mailbot.** A `pilot = true` setting does two things:
  - it requires `extractor = "api"`
  - it holds every contract for review, sending only an acknowledgement that contains no model output
- **Purge.**
  - The store knows which finished conversations are older than 30 days.
  - `ImapMailArchive` deletes the matching conversation from Gmail. It finds the customer's mail and every reply that references it, moves them to Trash and expunges them there.
  - `python -m contract_tracker.mailbot purge` lists what it would delete. It deletes only with `--confirm`.

**Tech Stack:**
- Python 3.12, pydantic 2, anthropic SDK, imaplib, sqlite3
- pytest, mypy strict

**Spec context:**
- `docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md`, section "Att bekräfta innan publicering"
- `web/src/app/security/page.tsx`

---

**Conventions for every task:**
- **Where to run commands:** from `~/contract-tracker`, with the project venv.
- **After every change:** both commands must be clean.
  - `.venv/bin/python -m pytest -q` must pass. There are 278 tests before this plan.
  - `.venv/bin/python -m mypy src tests` must print `Success`.
- **Branch:** work on `pilot-launch-blockers`. Create it from `main` in Task 1.
- **No real network, ever:**
  - Tests use fakes.
  - Never run the mailbot, `purge`, the invoice CLI or anything that calls Anthropic, Gmail or the Keychain.
  - The owner runs those by hand.
- **Style:** match the surrounding code.
  - descriptive names, no abbreviations
  - no comments unless the *why* is non-obvious
  - no error handling beyond what is shown
  - customer-facing mail text in Swedish, like the other replies
- **Commits:**
  - The message explains *why*.
  - End every message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - Stage files by name, never `git add -A`.

---

## File structure

| File | Responsibility |
|---|---|
| `src/contract_tracker/api_extraction.py` | `run_claude_api`, `anthropic_client`, `ApiExtractor` (modified) |
| `src/contract_tracker/invoices/price_extraction.py` | `PriceExtractor(client=None)` (modified) |
| `src/contract_tracker/invoices/invoice_extraction.py` | `InvoiceExtractor(client=None)` (modified) |
| `src/contract_tracker/invoices/__main__.py` | Concierge CLI on the API with `--keychain-account` (modified) |
| `src/contract_tracker/mailbot/config.py` | `pilot` setting and its validation (modified) |
| `src/contract_tracker/mailbot/replies.py` | `received_reply` (modified) |
| `src/contract_tracker/mailbot/bot.py` | Pilot hold (modified) |
| `src/contract_tracker/mailbot/store.py` | `purgeable_messages`, `delete_message` (modified) |
| `src/contract_tracker/mailbot/mail_archive.py` | `ImapMailArchive`: delete a conversation from Gmail |
| `src/contract_tracker/mailbot/purge.py` | `purge`: retention rule and order of deletion |
| `src/contract_tracker/mailbot/__main__.py` | `purge` command (modified) |
| `mailbot.example.toml` | Documents `pilot` (modified) |
| `tests/test_api_extraction.py`, `tests/mailbot/test_config.py`, `tests/mailbot/test_bot.py`, `tests/mailbot/test_store.py` | Extended tests |
| `tests/mailbot/test_mail_archive.py`, `tests/mailbot/test_purge.py` | New tests |

---

### Task 1: One API call for every schema; price and invoice extractors can use it

**Files:**
- Modify: `src/contract_tracker/api_extraction.py`
- Modify: `src/contract_tracker/invoices/price_extraction.py`
- Modify: `src/contract_tracker/invoices/invoice_extraction.py`
- Test: `tests/test_api_extraction.py`

- [ ] **Step 1: Create the branch**

```bash
git switch -c pilot-launch-blockers
```

- [ ] **Step 2: Write the failing tests**

Append to `tests/test_api_extraction.py`. Merge the new imports into the existing import block, sorted as the file already sorts them:
```python
from contract_tracker.invoices.invoice_extraction import INVOICE_SYSTEM_PROMPT, InvoiceExtractor
from contract_tracker.invoices.price_extraction import PRICE_SYSTEM_PROMPT, PriceExtractor
from contract_tracker.invoices.price_models import InvoiceData, PriceTerms
from tests.invoices.helpers import invoice, invoice_line, price_terms


def client_with(messages: FakeMessages) -> anthropic.Anthropic:
    return cast(anthropic.Anthropic, SimpleNamespace(messages=messages))


def test_price_extractor_with_a_client_sends_the_price_prompt_to_the_api() -> None:
    parsed = price_terms()
    messages = FakeMessages(SimpleNamespace(stop_reason="end_turn", parsed_output=parsed))
    assert PriceExtractor(client_with(messages)).extract("§ 2 Avgift") == parsed
    assert messages.kwargs["model"] == API_MODEL
    assert messages.kwargs["system"] == PRICE_SYSTEM_PROMPT
    assert messages.kwargs["output_format"] is PriceTerms
    assert messages.kwargs["messages"][0]["content"].endswith("§ 2 Avgift")


def test_invoice_extractor_with_a_client_sends_the_invoice_prompt_to_the_api() -> None:
    parsed = invoice([invoice_line("14500.00")])
    messages = FakeMessages(SimpleNamespace(stop_reason="end_turn", parsed_output=parsed))
    assert InvoiceExtractor(client_with(messages)).extract("Faktura 1001", price_terms()) == parsed
    assert messages.kwargs["system"] == INVOICE_SYSTEM_PROMPT
    assert messages.kwargs["output_format"] is InvoiceData
    assert "Faktura 1001" in messages.kwargs["messages"][0]["content"]


def test_price_extractor_api_refusal_becomes_extraction_error() -> None:
    messages = FakeMessages(SimpleNamespace(stop_reason="refusal", parsed_output=None))
    with pytest.raises(ExtractionError):
        PriceExtractor(client_with(messages)).extract("text")
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `.venv/bin/python -m pytest tests/test_api_extraction.py -q`
Expected: FAIL. `PriceExtractor()` takes no arguments yet, so the error is a TypeError about arguments.

- [ ] **Step 4: Make the API call generic**

Replace the body of `src/contract_tracker/api_extraction.py` below the imports with the code below. Add `from pydantic import BaseModel` to the imports.
```python
API_MODEL = "claude-opus-5-5"
MAX_TOKENS = 16000


def run_claude_api[SchemaT: BaseModel](
    client: anthropic.Anthropic, system_prompt: str, user_content: str, schema: type[SchemaT]
) -> SchemaT:
    try:
        response = client.messages.parse(
            model=API_MODEL,
            max_tokens=MAX_TOKENS,
            system=system_prompt,
            messages=[{"role": "user", "content": user_content}],
            output_format=schema,
        )
    except anthropic.APIError as error:
        raise ExtractionError(str(error)) from error
    if response.stop_reason == "refusal" or response.parsed_output is None:
        raise ExtractionError(f"no structured output, stop_reason={response.stop_reason}")
    return response.parsed_output


class ApiExtractor:
    def __init__(self, client: anthropic.Anthropic) -> None:
        self.client = client

    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms:
        return run_claude_api(self.client, SYSTEM_PROMPT, build_user_content(contract_text, sender), ExtractedTerms)


def anthropic_client(account: str) -> anthropic.Anthropic:
    # The key lives in the Keychain under the bot's address, like the Gmail app password.
    return anthropic.Anthropic(api_key=keychain_secret(ANTHROPIC_KEYCHAIN_SERVICE, account))


def build_api_extractor(account: str) -> ApiExtractor:
    return ApiExtractor(anthropic_client(account))
```
If mypy cannot infer `response.parsed_output` as `SchemaT`, read the installed SDK's `messages.parse` signature under `.venv/lib/python3.*/site-packages/anthropic/` and fix it with the narrowest typing change. Use a `cast` only if the SDK's type genuinely loses the parameter, and report it.

- [ ] **Step 5: Let the price and invoice extractors take a client**

In `src/contract_tracker/invoices/price_extraction.py`:
- Add the imports `import anthropic` and `from contract_tracker.api_extraction import run_claude_api`.
- Replace the class with:
```python
class PriceExtractor:
    def __init__(self, client: anthropic.Anthropic | None = None) -> None:
        # Without a client it runs on the Claude Code subscription, which is only for synthetic test documents.
        self.client = client

    def extract(self, contract_text: str) -> PriceTerms:
        content = build_price_content(contract_text)
        if self.client is None:
            return run_claude_cli(PRICE_SYSTEM_PROMPT, content, PriceTerms)
        return run_claude_api(self.client, PRICE_SYSTEM_PROMPT, content, PriceTerms)
```
In `src/contract_tracker/invoices/invoice_extraction.py`:
- Add the same two imports.
- Replace the class with:
```python
class InvoiceExtractor:
    def __init__(self, client: anthropic.Anthropic | None = None) -> None:
        # Without a client it runs on the Claude Code subscription, which is only for synthetic test documents.
        self.client = client

    def extract(self, invoice_text: str, price_terms: PriceTerms) -> InvoiceData:
        content = build_invoice_content(invoice_text, price_terms)
        if self.client is None:
            return run_claude_cli(INVOICE_SYSTEM_PROMPT, content, InvoiceData)
        return run_claude_api(self.client, INVOICE_SYSTEM_PROMPT, content, InvoiceData)
```
If importing `api_extraction` from the invoices package creates an import cycle, report it instead of restructuring.

- [ ] **Step 6: Run the tests to verify they pass**

Run: `.venv/bin/python -m pytest -q && .venv/bin/python -m mypy src tests`
Expected:
- 281 tests pass.
- mypy reports `Success`.

- [ ] **Step 7: Commit**

```bash
git add src/contract_tracker/api_extraction.py src/contract_tracker/invoices/price_extraction.py src/contract_tracker/invoices/invoice_extraction.py tests/test_api_extraction.py
git commit -m "$(cat <<'EOF'
Let price and invoice extraction run on the Anthropic API

The Security page promises that customer documents go through the API's
commercial terms; until now only contract extraction in the mail bot
could, while invoice checks always ran on the subscription.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: The concierge invoice CLI always uses the API

**Files:**
- Modify: `src/contract_tracker/invoices/__main__.py`

- [ ] **Step 1: Switch the CLI to the API**

In `src/contract_tracker/invoices/__main__.py`:
- Replace `from contract_tracker.extraction import ClaudeCliExtractor, ExtractionError, SenderContext, read_contract_text` with:
```python
from contract_tracker.api_extraction import ApiExtractor, anthropic_client
from contract_tracker.extraction import ExtractionError, SenderContext, read_contract_text
```
- After the `--sender-signature` argument, add:
```python
    check_command.add_argument("--keychain-account", required=True,
                               help="Keychain account holding the Anthropic API key, usually the bot's login address")
```
- Replace the three extraction lines inside `try:` with:
```python
        client = anthropic_client(arguments.keychain_account)
        extracted = ApiExtractor(client).extract(contract_text, sender)
        price_terms = PriceExtractor(client).extract(contract_text)
        invoice = InvoiceExtractor(client).extract(invoice_text, price_terms)
```

- [ ] **Step 2: Verify without calling anything**

Run:
```bash
.venv/bin/python -m pytest -q && .venv/bin/python -m mypy src tests
.venv/bin/python -m contract_tracker.invoices check --help | grep -- --keychain-account
```
Expected:
- All tests pass and mypy reports `Success`.
- The help text lists `--keychain-account`.

Do not run `check` itself.

- [ ] **Step 3: Commit**

```bash
git add src/contract_tracker/invoices/__main__.py
git commit -m "$(cat <<'EOF'
Run concierge invoice checks on the API, never the subscription

This CLI is the one that sees real customer invoices, so it must not
fall back to consumer terms; the synthetic-corpus scripts keep the CLI
path explicitly.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: A pilot setting that requires the API

**Files:**
- Modify: `src/contract_tracker/mailbot/config.py`
- Modify: `mailbot.example.toml`
- Test: `tests/mailbot/test_config.py`

- [ ] **Step 1: Write the failing tests**

Append to `tests/mailbot/test_config.py`. `pytest` is not imported there yet, so add `import pytest` to the imports.
```python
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/bin/python -m pytest tests/mailbot/test_config.py -q`
Expected: FAIL with `AttributeError: 'MailbotConfig' object has no attribute 'pilot'`.

- [ ] **Step 3: Implement**

In `src/contract_tracker/mailbot/config.py`:
- Add a last field to `MailbotConfig`, after `imap_folder: str`:
```python
    # Real customers: every answer waits for a person, and documents must go through the API.
    pilot: bool = False
```
- In `load_config`, directly after the `extractor` validation, add:
```python
    pilot = bool(raw.get("pilot", False))
    if pilot and extractor != "api":
        raise ValueError("pilot mode needs extractor = 'api' so customer documents go through the Anthropic API")
```
- Add `pilot=pilot,` as the last argument of the `MailbotConfig(...)` call.

In `mailbot.example.toml`, add at the end:
```toml
# true for real customers: every answer waits for `approve`, and extractor must be "api"
pilot = false
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/python -m pytest -q && .venv/bin/python -m mypy src tests`
Expected:
- 284 tests pass.
- mypy reports `Success`.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/mailbot/config.py mailbot.example.toml tests/mailbot/test_config.py
git commit -m "$(cat <<'EOF'
Add a pilot setting that refuses to run real customers on the subscription

Pilot customers send real contracts, so the config itself must make the
API the only allowed path instead of relying on the operator to remember.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: In pilot mode every contract waits for a person

**Files:**
- Modify: `src/contract_tracker/mailbot/replies.py`
- Modify: `src/contract_tracker/mailbot/bot.py`
- Test: `tests/mailbot/test_bot.py`

- [ ] **Step 1: Write the failing tests**

In `tests/mailbot/test_bot.py`, change `make_bot` so it takes a `pilot` flag. Replace the function with:
```python
def make_bot(tmp_path: Path, extractor: FakeExtractor | None = None, pilot: bool = False) -> tuple[Bot, FakeSender]:
    config = MailbotConfig(
        "bot@example.com", "op@example.com", ("@kund.se",), "api" if pilot else "cli", tmp_path / "db.sqlite3", 60,
        "bot@example.com", "INBOX", pilot,
    )
    sender = FakeSender()
    bot = Bot(
        config, FakeSource([MAIL]), extractor or FakeExtractor(), sender, Store(config.database_path),
        today=lambda: date(2026, 10, 1),
    )
    return bot, sender
```
Then append these tests. Add `from contract_tracker.mailbot.bot import PILOT_REVIEW_REASON` to the existing `contract_tracker.mailbot.bot` import, and add `from contract_tracker.mailbot.operator import approve`.
```python
def test_pilot_holds_a_clear_contract_and_only_acknowledges(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path, pilot=True)
    bot.process(MAIL)
    [acknowledgement] = sender.sent
    assert acknowledgement.invite is None
    assert "går en person igenom" in acknowledgement.body
    assert acknowledgement.bcc == "op@example.com"
    [waiting] = bot.store.awaiting_review()
    assert waiting.reasons == [PILOT_REVIEW_REASON]
    assert bot.store.message_status(MAIL.message_id) == "done"


def test_pilot_does_not_send_model_text_for_an_unclear_contract(tmp_path: Path) -> None:
    ambiguity = "§5 och Bilaga 2 anger olika uppsägningstid"
    bot, sender = make_bot(tmp_path, FakeExtractor({**GOOD_TERMS, "ambiguities": [ambiguity]}), pilot=True)
    bot.process(MAIL)
    [acknowledgement] = sender.sent
    assert ambiguity not in acknowledgement.body
    [waiting] = bot.store.awaiting_review()
    assert waiting.reasons[0] == PILOT_REVIEW_REASON
    assert any(ambiguity in reason for reason in waiting.reasons)


def test_approving_a_pilot_contract_sends_the_summary_and_invites(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path, pilot=True)
    bot.process(MAIL)
    [waiting] = bot.store.awaiting_review()
    approve(bot, waiting.id, {})
    assert [mail.invite is not None for mail in sender.sent] == [False, False, True, True]
    assert bot.store.awaiting_review() == []
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/bin/python -m pytest tests/mailbot/test_bot.py -q`
Expected: FAIL with an ImportError for `PILOT_REVIEW_REASON`.

- [ ] **Step 3: Add the acknowledgement reply**

In `src/contract_tracker/mailbot/replies.py`, add after `review_reply`:
```python
def received_reply(thread: Thread, contract_id: int, operator_address: str) -> OutgoingMail:
    body = (
        "Hej!\n\nTack, vi har tagit emot avtalet. Under piloten går en person igenom varje svar innan vi skickar det, "
        f"och du får svaret inom två arbetsdagar.\n\n{SIGNATURE}\n\nAvtals-id: ct-{contract_id}"
    )
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject), body=body,
        bcc=operator_address, in_reply_to=thread.message_id,
    )
```

- [ ] **Step 4: Hold every contract in pilot mode**

In `src/contract_tracker/mailbot/bot.py`:
- Add `received_reply` to the `replies` import, keeping it alphabetical.
- Below `BULK_PRECEDENCE`, add:
```python
PILOT_REVIEW_REASON = "pilot: a person reviews every answer before it is sent"
```
- In `process`, directly after `decision = review(extracted, text, self.today())`, insert:
```python
        if self.config.pilot:
            contract_id = self.store.save_contract(
                mail.message_id, mail.sender_address, mail.subject, extracted.model_dump_json(),
                "needs_review" if decision.needs_review else "ok", [PILOT_REVIEW_REASON, *decision.reasons],
                "awaiting_review",
            )
            self.sender.send(received_reply(thread, contract_id, self.config.operator_address))
            self.store.mark_done(mail.message_id)
            return
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `.venv/bin/python -m pytest -q && .venv/bin/python -m mypy src tests`
Expected:
- 287 tests pass, and every existing bot test still passes.
- mypy reports `Success`.

- [ ] **Step 6: Commit**

```bash
git add src/contract_tracker/mailbot/replies.py src/contract_tracker/mailbot/bot.py tests/mailbot/test_bot.py
git commit -m "$(cat <<'EOF'
Hold every pilot answer for a person and send only a receipt

The Security page says a person reviews each answer during the pilot;
the bot used to mail summaries and invites on its own whenever the gate
passed, and review replies carried model text unchecked.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 5: The store knows what is old enough to purge

**Files:**
- Modify: `src/contract_tracker/mailbot/store.py`
- Test: `tests/mailbot/test_store.py`

The rules:
- A conversation can be purged when its message is finished (`done` or `failed`) and no contract from it awaits review.
- Its last activity must be older than the cutoff. Last activity is the latest of three things: the message's `received_at`, its contracts' `created_at`, and the `sent_at` of their sent events.
- All timestamps are UTC ISO strings from `now()`, so comparing them as strings is correct.

- [ ] **Step 1: Write the failing tests**

Append to `tests/mailbot/test_store.py`:
```python
OLD = "2026-01-01T00:00:00+00:00"
CUTOFF = "2026-06-01T00:00:00+00:00"


def finished_message(store: Store, message_id: str) -> None:
    store.record_attempt(message_id, "anna@kund.se", "Avtal")
    store.mark_done(message_id)


def age_everything(store: Store) -> None:
    with store.connection:
        store.connection.execute("UPDATE messages SET received_at = ?", (OLD,))
        store.connection.execute("UPDATE contracts SET created_at = ?", (OLD,))
        store.connection.execute("UPDATE sent_events SET sent_at = ?", (OLD,))


def test_old_finished_message_is_purgeable(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    finished_message(store, "<a@x>")
    age_everything(store)
    assert store.purgeable_messages(CUTOFF) == ["<a@x>"]


def test_recent_and_pending_messages_are_kept(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    finished_message(store, "<recent@x>")
    store.record_attempt("<pending@x>", "anna@kund.se", "Avtal")
    with store.connection:
        store.connection.execute("UPDATE messages SET received_at = ? WHERE message_id = '<pending@x>'", (OLD,))
    assert store.purgeable_messages(CUTOFF) == []


def test_message_awaiting_review_is_kept_however_old(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    finished_message(store, "<a@x>")
    store.save_contract("<a@x>", "anna@kund.se", "Avtal", "{}", "ok", [], "awaiting_review")
    age_everything(store)
    assert store.purgeable_messages(CUTOFF) == []


def test_a_recent_reply_keeps_an_old_message(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    finished_message(store, "<a@x>")
    contract_id = store.save_contract("<a@x>", "anna@kund.se", "Avtal", "{}", "ok", [], "approved")
    age_everything(store)
    store.record_sent_event(contract_id, CalendarEvent(date=date(2028, 9, 29), kind="deadline", title="Säg upp", period=0), "uid-1")
    assert store.purgeable_messages(CUTOFF) == []


def test_delete_message_removes_its_contract_and_events(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    finished_message(store, "<a@x>")
    contract_id = store.save_contract("<a@x>", "anna@kund.se", "Avtal", "{}", "ok", [], "sent")
    store.record_sent_event(contract_id, CalendarEvent(date=date(2028, 9, 29), kind="deadline", title="Säg upp", period=0), "uid-1")
    store.delete_message("<a@x>")
    assert store.message_status("<a@x>") is None
    assert store.sent_event_uids(contract_id) == []
    with pytest.raises(KeyError):
        store.contract(contract_id)
```
Add `import pytest` to the file's imports. `date` and `CalendarEvent` are already imported there.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/bin/python -m pytest tests/mailbot/test_store.py -q`
Expected: FAIL with `AttributeError: 'Store' object has no attribute 'purgeable_messages'`.

- [ ] **Step 3: Implement**

Add these two methods to `Store` in `src/contract_tracker/mailbot/store.py`, after `sent_event_uids`:
```python
    def purgeable_messages(self, cutoff: str) -> list[str]:
        rows = self.connection.execute(
            """
            SELECT message_id FROM messages AS message
            WHERE status IN ('done', 'failed')
              AND NOT EXISTS (
                  SELECT 1 FROM contracts
                  WHERE contracts.message_id = message.message_id AND contracts.status = 'awaiting_review'
              )
              AND MAX(
                  received_at,
                  COALESCE((SELECT MAX(created_at) FROM contracts
                            WHERE contracts.message_id = message.message_id), ''),
                  COALESCE((SELECT MAX(sent_at) FROM sent_events
                            JOIN contracts ON contracts.id = sent_events.contract_id
                            WHERE contracts.message_id = message.message_id), '')
              ) < ?
            ORDER BY received_at
            """,
            (cutoff,),
        ).fetchall()
        return [row[0] for row in rows]

    def delete_message(self, message_id: str) -> None:
        with self.connection:
            self.connection.execute(
                "DELETE FROM sent_events WHERE contract_id IN (SELECT id FROM contracts WHERE message_id = ?)",
                (message_id,),
            )
            self.connection.execute("DELETE FROM contracts WHERE message_id = ?", (message_id,))
            self.connection.execute("DELETE FROM messages WHERE message_id = ?", (message_id,))
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/python -m pytest -q && .venv/bin/python -m mypy src tests`
Expected:
- 292 tests pass.
- mypy reports `Success`.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/mailbot/store.py tests/mailbot/test_store.py
git commit -m "$(cat <<'EOF'
Teach the store which conversations are past the 30-day promise

Retention counts from our last reply, not from receipt, and never touches
a contract still waiting for review, so a slow approval cannot delete a
customer's documents before they get their answer.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 6: Delete a conversation from Gmail

**Files:**
- Create: `src/contract_tracker/mailbot/mail_archive.py`
- Test: `tests/mailbot/test_mail_archive.py`

Gmail only removes a label when a mail is expunged from a label folder, and the mail stays in All Mail. To delete it for good, find the conversation in All Mail, move it to Trash, and expunge it there. A conversation is the customer's mail (`Message-ID`) plus everything that references it (`References`): the bot's replies, the invites and the operator's copies. Folder names depend on the account language, so they are found through the IMAP special-use flags `\All` and `\Trash`.

- [ ] **Step 1: Write the failing tests**

`tests/mailbot/test_mail_archive.py`:
```python
import imaplib
from typing import Any, cast

import pytest

from contract_tracker.mailbot.mail_archive import ImapMailArchive, conversation_criteria, special_folder

SWEDISH_FOLDERS = [
    b'(\\HasNoChildren) "/" "INBOX"',
    b'(\\All \\HasNoChildren) "/" "[Gmail]/Alla mail"',
    b'(\\HasNoChildren \\Trash) "/" "[Gmail]/Papperskorgen"',
]


class FakeImap:
    def __init__(self, uids_by_folder: dict[str, bytes]) -> None:
        self.uids_by_folder = uids_by_folder
        self.selected = ""
        self.calls: list[tuple[str, ...]] = []

    def __enter__(self) -> "FakeImap":
        return self

    def __exit__(self, *exception: object) -> None:
        return None

    def login(self, user: str, password: str) -> tuple[str, list[bytes]]:
        self.calls.append(("login", user))
        return "OK", [b""]

    def list(self) -> tuple[str, list[bytes]]:
        return "OK", SWEDISH_FOLDERS

    def select(self, mailbox: str) -> tuple[str, list[bytes]]:
        self.selected = mailbox
        self.calls.append(("select", mailbox))
        return "OK", [b"1"]

    def uid(self, command: str, *arguments: str) -> tuple[str, list[Any]]:
        self.calls.append((command, *arguments))
        if command == "SEARCH":
            return "OK", [self.uids_by_folder.get(self.selected, b"")]
        return "OK", [b""]

    def expunge(self) -> tuple[str, list[bytes]]:
        self.calls.append(("expunge",))
        return "OK", [b""]


def archive_with(fake: FakeImap) -> ImapMailArchive:
    return ImapMailArchive("bot@example.com", "secret", connect=lambda: cast(imaplib.IMAP4, fake))


def test_special_folders_are_found_by_flag_not_by_name() -> None:
    assert special_folder(SWEDISH_FOLDERS, "\\All") == "[Gmail]/Alla mail"
    assert special_folder(SWEDISH_FOLDERS, "\\Trash") == "[Gmail]/Papperskorgen"


def test_missing_special_folder_is_an_error() -> None:
    with pytest.raises(LookupError):
        special_folder([b'(\\HasNoChildren) "/" "INBOX"'], "\\Trash")


def test_conversation_is_the_mail_and_everything_that_references_it() -> None:
    assert conversation_criteria("<abc@kund.se>") == (
        "OR", "HEADER", "Message-ID", '"<abc@kund.se>"', "HEADER", "References", '"<abc@kund.se>"',
    )


def test_conversation_is_moved_to_trash_and_expunged_there() -> None:
    fake = FakeImap({'"[Gmail]/Alla mail"': b"11 12 13", '"[Gmail]/Papperskorgen"': b"7 8 9"})
    assert archive_with(fake).delete_conversation("<abc@kund.se>") == 3
    criteria = conversation_criteria("<abc@kund.se>")
    assert fake.calls == [
        ("login", "bot@example.com"),
        ("select", '"[Gmail]/Alla mail"'),
        ("SEARCH", *criteria),
        ("MOVE", "11,12,13", '"[Gmail]/Papperskorgen"'),
        ("select", '"[Gmail]/Papperskorgen"'),
        ("SEARCH", *criteria),
        ("STORE", "7,8,9", "+FLAGS", "(\\Deleted)"),
        ("expunge",),
    ]


def test_nothing_found_deletes_nothing() -> None:
    fake = FakeImap({})
    assert archive_with(fake).delete_conversation("<gone@kund.se>") == 0
    assert not any(call[0] in ("MOVE", "STORE", "expunge") for call in fake.calls)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/bin/python -m pytest tests/mailbot/test_mail_archive.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'contract_tracker.mailbot.mail_archive'`.

- [ ] **Step 3: Implement**

`src/contract_tracker/mailbot/mail_archive.py`:
```python
import imaplib
import re
from collections.abc import Callable
from typing import Protocol

from contract_tracker.mailbot.mail_source import IMAP_HOST

LIST_LINE = re.compile(r'\((?P<flags>[^)]*)\) "(?P<delimiter>[^"]*)" (?P<name>.+)')


class MailArchive(Protocol):
    def delete_conversation(self, message_id: str) -> int: ...


def special_folder(list_lines: list[bytes], flag: str) -> str:
    for line in list_lines:
        match = LIST_LINE.match(line.decode())
        if match and flag in match["flags"].split():
            return match["name"].strip('"')
    raise LookupError(f"the mailbox has no folder flagged {flag}")


def quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def conversation_criteria(message_id: str) -> tuple[str, ...]:
    return ("OR", "HEADER", "Message-ID", quoted(message_id), "HEADER", "References", quoted(message_id))


def search_uids(imap: imaplib.IMAP4, criteria: tuple[str, ...]) -> list[str]:
    _, data = imap.uid("SEARCH", *criteria)
    found = data[0] if data else b""
    return found.decode().split() if isinstance(found, bytes) else []


def connect_to_gmail() -> imaplib.IMAP4:
    return imaplib.IMAP4_SSL(IMAP_HOST)


class ImapMailArchive:
    def __init__(self, address: str, password: str, connect: Callable[[], imaplib.IMAP4] = connect_to_gmail) -> None:
        self.address = address
        self.password = password
        self.connect = connect

    def delete_conversation(self, message_id: str) -> int:
        criteria = conversation_criteria(message_id)
        with self.connect() as imap:
            imap.login(self.address, self.password)
            _, listing = imap.list()
            folders = [line for line in listing if isinstance(line, bytes)]
            all_mail = quoted(special_folder(folders, "\\All"))
            trash = quoted(special_folder(folders, "\\Trash"))
            # Expunging from a label only removes the label in Gmail; mail is gone for good only once expunged from Trash.
            imap.select(all_mail)
            found = search_uids(imap, criteria)
            if found:
                imap.uid("MOVE", ",".join(found), trash)
            imap.select(trash)
            trashed = search_uids(imap, criteria)
            if trashed:
                imap.uid("STORE", ",".join(trashed), "+FLAGS", "(\\Deleted)")
                imap.expunge()
            return len(found)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/python -m pytest -q && .venv/bin/python -m mypy src tests`
Expected:
- 297 tests pass.
- mypy reports `Success`.

If mypy rejects a call because of how the typeshed declares `imaplib`, fix it with the narrowest change and report it. An example is the type of `listing`.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/mailbot/mail_archive.py tests/mailbot/test_mail_archive.py
git commit -m "$(cat <<'EOF'
Delete a whole conversation from Gmail, not just its label

Gmail keeps expunged label mail in All Mail and Trash keeps it another
30 days, so honouring our deletion promise means finding the customer's
mail and every reply to it and expunging them from Trash.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 7: The purge rule and the `purge` command

**Files:**
- Create: `src/contract_tracker/mailbot/purge.py`
- Modify: `src/contract_tracker/mailbot/__main__.py`
- Test: `tests/mailbot/test_purge.py`

- [ ] **Step 1: Write the failing tests**

`tests/mailbot/test_purge.py`:
```python
from datetime import datetime, timezone
from pathlib import Path

from contract_tracker.mailbot.purge import purge
from contract_tracker.mailbot.store import Store

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


class FakeArchive:
    def __init__(self, failing: str | None = None) -> None:
        self.deleted: list[str] = []
        self.failing = failing

    def delete_conversation(self, message_id: str) -> int:
        if message_id == self.failing:
            raise OSError("connection lost")
        self.deleted.append(message_id)
        return 2


def store_with_old_and_new(tmp_path: Path) -> Store:
    store = Store(tmp_path / "db.sqlite3")
    for message_id in ("<old@x>", "<new@x>"):
        store.record_attempt(message_id, "anna@kund.se", "Avtal")
        store.mark_done(message_id)
    with store.connection:
        store.connection.execute(
            "UPDATE messages SET received_at = '2026-04-01T00:00:00+00:00' WHERE message_id = '<old@x>'"
        )
        store.connection.execute(
            "UPDATE messages SET received_at = '2026-05-20T00:00:00+00:00' WHERE message_id = '<new@x>'"
        )
    return store


def test_without_confirm_nothing_is_deleted(tmp_path: Path) -> None:
    store = store_with_old_and_new(tmp_path)
    archive = FakeArchive()
    assert purge(store, archive, NOW, confirm=False) == ["<old@x>"]
    assert archive.deleted == []
    assert store.message_status("<old@x>") == "done"


def test_with_confirm_mail_and_rows_older_than_30_days_are_deleted(tmp_path: Path) -> None:
    store = store_with_old_and_new(tmp_path)
    archive = FakeArchive()
    assert purge(store, archive, NOW, confirm=True) == ["<old@x>"]
    assert archive.deleted == ["<old@x>"]
    assert store.message_status("<old@x>") is None
    assert store.message_status("<new@x>") == "done"


def test_rows_stay_when_the_mail_could_not_be_deleted(tmp_path: Path) -> None:
    store = store_with_old_and_new(tmp_path)
    try:
        purge(store, FakeArchive(failing="<old@x>"), NOW, confirm=True)
    except OSError:
        pass
    assert store.message_status("<old@x>") == "done"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/bin/python -m pytest tests/mailbot/test_purge.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'contract_tracker.mailbot.purge'`.

- [ ] **Step 3: Implement the rule**

`src/contract_tracker/mailbot/purge.py`:
```python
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
```

- [ ] **Step 4: Add the command**

In `src/contract_tracker/mailbot/__main__.py`:
- Add the imports:
```python
from datetime import datetime, timezone

from contract_tracker.mailbot.mail_archive import ImapMailArchive
from contract_tracker.mailbot.purge import RETENTION, purge
```
- After the `approve_parser` arguments, add:
```python
    purge_parser = commands.add_parser("purge", help="Delete conversations answered more than 30 days ago")
    purge_parser.add_argument("--confirm", action="store_true", help="Delete for real; without it, only list")
```
- Replace `bot = build_bot(load_config(arguments.config))` with:
```python
    config = load_config(arguments.config)
    bot = build_bot(config)
```
- Before the final `else:` branch, add:
```python
    elif arguments.command == "purge":
        archive = ImapMailArchive(config.login_address, keychain_secret(GMAIL_KEYCHAIN_SERVICE, config.login_address))
        message_ids = purge(bot.store, archive, datetime.now(timezone.utc), arguments.confirm)
        for message_id in message_ids:
            print(message_id)
        verb = "Deleted" if arguments.confirm else "Would delete (run again with --confirm)"
        print(f"{verb}: {len(message_ids)} conversation(s) older than {RETENTION.days} days")
```

- [ ] **Step 5: Run the tests and check the command's help**

Run:
```bash
.venv/bin/python -m pytest -q && .venv/bin/python -m mypy src tests
.venv/bin/python -c "import ast, pathlib; ast.parse(pathlib.Path('src/contract_tracker/mailbot/__main__.py').read_text())"
```
Expected:
- 300 tests pass.
- mypy reports `Success`.
- The parse check prints nothing.

Do not run `python -m contract_tracker.mailbot`. Its module calls `main()` on import and would read the Keychain.

- [ ] **Step 6: Commit**

```bash
git add src/contract_tracker/mailbot/purge.py src/contract_tracker/mailbot/__main__.py tests/mailbot/test_purge.py
git commit -m "$(cat <<'EOF'
Add a purge command that keeps the 30-day deletion promise

It lists by default and deletes only with --confirm, because it removes
customer mail from the operator's real Gmail and cannot be undone.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 8: Update the launch checklist

**Files:**
- Modify: `docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md`

- [ ] **Step 1: Rewrite the three checklist items this plan addresses**

In the section "Att bekräfta innan publicering", replace three bullets. In each case the old bullet starts with the bold phrase given, and the replacement keeps that phrase.

Replace the bullet starting `**Alla kunddokument går via Anthropics API**` with:
```markdown
  - **Alla kunddokument går via Anthropics API**, där de kommersiella villkoren gäller: ingen träning och radering inom 30 dagar.
    - Fakturaverktyget för concierge kör alltid via API:t (`--keychain-account`).
    - Mejlboten kräver API:t när `pilot = true`.
    - Kvar att göra: `python -m contract_tracker` och utvärderingsskripten kör fortfarande på prenumerationen. De får bara användas för syntetiska dokument.
```
Replace the bullet starting `**Dokumenten raderas faktiskt 30 dagar efter svaret**` with:
```markdown
  - **Dokumenten raderas faktiskt 30 dagar efter svaret.**
    - Kommandot `python -m contract_tracker.mailbot purge --confirm` raderar hela konversationen ur Gmail och raderna ur databasen. Utan `--confirm` listar det bara.
    - Kvar att göra:
      - Kör kommandot dagligen, manuellt eller via launchd. Testkör det först utan `--confirm`.
      - Radera concierge-filerna i `corpus-invoices-real/` för hand.
```
Replace the bullet starting `**En människa granskar varje svar under piloten.**` with:
```markdown
  - **En människa granskar varje svar under piloten.**
    - Med `pilot = true` skickar mejlboten bara ett mottagningskvitto. Allt annat väntar på `approve`.
    - Kvar att göra: sätt `pilot = true` i `mailbot.toml` innan den första riktiga kunden.
```

- [ ] **Step 2: Commit**

```bash
git add docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md
git commit -m "$(cat <<'EOF'
Record which launch blockers the code now covers and what is left

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```
