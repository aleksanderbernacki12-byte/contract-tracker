# Contract Tracker

Reads contracts that customers email in, finds the dates that matter (notice deadlines, renewals, option windows) and
sends them back as a summary with calendar invites. An AI model only reads the document. Plain code computes every
date and amount, and a review gate decides what a person must check before anything is sent.

| Part | Where | What it does |
|---|---|---|
| Extraction | `src/contract_tracker/extraction.py`, `api_extraction.py` | Turns contract text into typed terms (`models.py`) |
| Review gate | `src/contract_tracker/review_gate.py` | Holds anything unclear, unquoted or implausible for a person |
| Date engine | `src/contract_tracker/date_engine.py` | Computes deadlines; no AI involved |
| Mailbot | `src/contract_tracker/mailbot/` | Polls Gmail, answers, stores state in SQLite |
| Invoice check | `src/contract_tracker/invoices/` | Compares an invoice against its contract (spike) |
| Website | `web/` | Next.js marketing site and pilot request form (Neon Postgres) |

## Set up

Python 3.12 or later, [uv](https://docs.astral.sh/uv/) and pnpm.

```sh
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.lock
uv pip install --python .venv/bin/python --no-deps -e .
(cd web && pnpm install)
```

## Check

```sh
scripts/check.sh   # Python tests, mypy, web tests, tsc, ESLint
```

## Run the mailbot

1. Copy `mailbot.example.toml` to `mailbot.toml` and fill it in. Real customers need `pilot = true` and
   `extractor = "api"`.
2. Put the Gmail app password in the macOS Keychain (service `contract-tracker-gmail`). With `extractor = "api"`, put
   the Anthropic key there too (service `contract-tracker-anthropic`). The account for both is the login address.
3. Run it:

```sh
.venv/bin/python -m contract_tracker.mailbot once        # poll the inbox once
.venv/bin/python scripts/install_launchd.py              # poll every minute in the background
.venv/bin/python -m contract_tracker.mailbot list        # contracts waiting for review or cut off mid-delivery
.venv/bin/python -m contract_tracker.mailbot approve ct-12 --set 'notice_period={"value": 3, "unit": "months"}'
.venv/bin/python -m contract_tracker.mailbot purge       # list conversations past retention; add --confirm to delete
```

In pilot mode, every answer waits for `approve`. If an approval stops halfway, run `approve ct-12` again without
`--set`: it sends only the mails that did not go out.

## Lock file

`requirements.lock` holds the exact versions the tests last passed with. After upgrading a dependency, run the checks
and regenerate it with the command at the top of the file.
