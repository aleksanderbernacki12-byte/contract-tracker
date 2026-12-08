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

## Set up

Python 3.12 or later and [uv](https://docs.astral.sh/uv/). The Forwardly website lives in its own repository, `forwardly-web`.

```sh
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.lock
uv pip install --python .venv/bin/python --no-deps -e .
```

## Check

```sh
scripts/check.sh   # Python tests and mypy
```

## Run the mailbot

1. Copy `mailbot.example.toml` to `mailbot.toml` and fill it in. Real customers need `pilot = true` and
   `extractor = "api"`.
2. Put the Gmail app password in the macOS Keychain (service `contract-tracker-gmail`). With `extractor = "api"`, put
   the Anthropic key there too (service `contract-tracker-anthropic`). The account for both is the login address.
3. Run it:

```sh
.venv/bin/python -m contract_tracker.mailbot once        # poll the inbox once
.venv/bin/python scripts/install_launchd.py              # poll every minute and purge daily at 03:30 in the background
.venv/bin/python -m contract_tracker.mailbot list        # contracts waiting for review or cut off mid-delivery
.venv/bin/python -m contract_tracker.mailbot approve ct-12 --set 'notice_period={"value": 3, "unit": "months"}'
.venv/bin/python -m contract_tracker.mailbot purge       # list conversations past retention; add --confirm to delete
```

In pilot mode, every answer waits for `approve`. If an approval stops halfway, run `approve ct-12` again without
`--set`: it sends only the mails that did not go out.

## Cost per call

Every model call, through the CLI or the API, appends one line to `logs/usage.jsonl` (override with
`CONTRACT_TRACKER_USAGE_LOG`): document type, model, tokens, duration, whether it succeeded and, for CLI calls, the
cost the CLI reports. Failed calls are logged too. Writing the log can never break an extraction.

```sh
.venv/bin/python -m contract_tracker.usage_log      # calls, failures, total and median cost per document type
```

## When the bot keeps failing

`mailbot run` counts failed polls and failed start-ups in `mailbot.sqlite3.health.json`, so the count survives
launchd's restarts. After five failures in a row it sends a macOS notification and emails `operator_address`, repeats
every six hours while it is still failing, and says so when it works again. A failed start waits one poll interval
before exiting, so launchd does not restart a broken bot every ten seconds.

## MCP server for agents

`contract_tracker.mcp_server` lets an agent (Claude Code, Claude Desktop, any MCP client) read the tracker, never act
on it:

| Tool | What it returns |
|---|---|
| `review_queue` | Contracts held for a person, with reasons and the reply-by date |
| `contract` | One contract: extracted terms, decision, planned and delivered events |
| `compute_deadlines` | Deadlines from the deterministic date engine for given terms; no model involved |
| `bot_health` | Last poll, whether the loop is stale, failures in a row |
| `usage_summary` | Model calls, failures and cost per document type |

- **Read-only:** the database is opened with SQLite `mode=ro`. Approving and sending mail stay with `mailbot approve`.
- **Audited:** every call, allowed or refused, goes to `logs/mcp-audit.jsonl`.
- **Kill switch:** `touch mcp.disabled` (or `CONTRACT_TRACKER_MCP_DISABLED=1`) makes every tool refuse and tell the
  agent why; delete the file to switch back on. No restart needed.

```sh
uv pip install --python .venv/bin/python "mcp>=2.3"
claude mcp add contract-tracker -- "$PWD/.venv/bin/python" -m contract_tracker.mcp_server --config "$PWD/mailbot.toml"
```

## Lock file

`requirements.lock` holds the exact versions the tests last passed with. After upgrading a dependency, run the checks
and regenerate it with the command at the top of the file.
