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
| Contract search | `src/contract_tracker/rag/` | Answers questions across many contracts, quoting the clause |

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
| `search_contracts` | The clauses that best answer a question, from the contract search index (below) |

- **Read-only:** the database is opened with SQLite `mode=ro`. Approving and sending mail stay with `mailbot approve`.
- **Audited:** every call, allowed or refused, goes to `logs/mcp-audit.jsonl`.
- **Kill switch:** `touch mcp.disabled` (or `CONTRACT_TRACKER_MCP_DISABLED=1`) makes every tool refuse and tell the
  agent why; delete the file to switch back on. No restart needed.

```sh
uv pip install --python .venv/bin/python "mcp>=2.3"
claude mcp add contract-tracker -- "$PWD/.venv/bin/python" -m contract_tracker.mcp_server --config "$PWD/mailbot.toml"
```

## Ask questions across contracts

`contract_tracker.rag` answers questions such as "Hur hög självrisk får vi ha på leasingbilarna?" across a folder of
contracts, and shows the clause each answer rests on.

```sh
uv pip install --python .venv/bin/python fastembed                 # local models; first index downloads ~3 GB
.venv/bin/python -m contract_tracker.rag index corpus-blind corpus-blind-en   # build or refresh rag.sqlite3
.venv/bin/python -m contract_tracker.rag search "självrisk leasingbilar"     # best clauses, no model call
.venv/bin/python -m contract_tracker.rag ask "Hur hög självrisk får vi ha på leasingbilarna?"
```

How a question is answered:

1. **Chunks follow clauses.** Contracts are split at section headings and sub-clauses, never mid-clause, and each chunk
   keeps its contract title, section and PDF page.
2. **Two searches, one ranking.** SQLite FTS5 (BM25) finds exact names, amounts and clause numbers; a local
   multilingual embedding model (`intfloat/multilingual-e5-large`) finds the same meaning in other words or another
   language. Reciprocal rank fusion merges them, and a local cross-encoder
   (`jinaai/jina-reranker-v2-base-multilingual`) rereads the best 15 of each list together with the question.
   Contract text never leaves the machine to be searched.
3. **Answers must quote.** The model sees only the retrieved clauses, treats them as data rather than instructions,
   and must cite every statement with a verbatim quote. Plain code then checks each quote against the clause it
   cites. One quote that is not there withholds the whole answer. "The contracts do not say" is a valid answer.

The index mirrors the folders it is built from: unchanged files are skipped, changed ones re-chunked, deleted ones
removed. It refuses to mix vectors from two embedding models. `rag.sqlite3` holds contract text and is never committed.

### How well it finds the clause

`scripts/evaluate_retrieval.py` asks 50 questions about the 56 synthetic contracts (`rag-eval/questions.json`),
written the way a property manager would ask, many in Swedish about English contracts. A hit is a chunk from the right
contract that contains the answering passage.

| Search | Right clause first | In top 3 | In top 5 |
|---|---|---|---|
| Keyword only (BM25) | 34% | 50% | 54% |
| Semantic only (e5-large) | 68% | 74% | 78% |
| Hybrid (fusion) | 50% | 60% | 74% |
| **Hybrid + reranker** | **78%** | **90%** | **90%** |

Fusion alone scores below semantic search, because across 56 similar contracts keyword matches are noisy; the
reranker is what makes combining them pay off. With the smaller `paraphrase-multilingual-MiniLM-L12-v2` the full
pipeline reached 68% / 78% / 78%. The five questions still missed are Swedish questions about English clauses that
share no words with them ("skadestånd" against "liability"): neither search ranks the clause in its top 15. Full
ranks per question are in `results/rag-retrieval.json`.

`scripts/evaluate_answers.py` runs the questions end to end, plus six the contracts cannot answer, and counts answers
that are shown but wrong; withheld answers are counted as safe failures.

## Lock file

`requirements.lock` holds the exact versions the tests last passed with. After upgrading a dependency, run the checks
and regenerate it with the command at the top of the file.
