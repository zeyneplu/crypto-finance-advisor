# crypto-finance-advisor

A student portfolio project, under construction: a full-stack app that will give
buy / sell / hold signals for crypto assets and track personal expenses.

> **Educational only — not financial advice.** Nothing this project outputs
> should be used to make investment decisions.

## What works right now

Backend only:

- `GET /api/health`
- Expense tracking API backed by SQLite, with input validation:

  | Method | Path | What it does |
  | --- | --- | --- |
  | `GET` | `/api/expenses` | List expenses, newest date first |
  | `POST` | `/api/expenses` | Create. `description` and `amount` required; `category` and `date` (`YYYY-MM-DD`, default today) optional |
  | `GET` | `/api/expenses/<id>` | Fetch one |
  | `PUT` | `/api/expenses/<id>` | Update only the fields sent |
  | `DELETE` | `/api/expenses/<id>` | Delete |

  Invalid input returns `400` with a message per field.
- Automatic expense categorisation: a small scikit-learn text classifier,
  trained from a hand-written seed file (`backend/app/data/expense_seed.csv`)
  each time the server starts. When an expense is created without a category,
  the classifier fills one in and the expense is marked
  `"category_source": "auto"`; categories set by a person are marked `"user"`.
  When it is unsure it answers `other`. It is trained on about 150 example
  descriptions, so expect mistakes; you can always change the category.

  | Method | Path | What it does |
  | --- | --- | --- |
  | `POST` | `/api/expenses/classify` | Suggest a category for `{"description": ...}` without saving anything |
- Bank-statement CSV import and a spending summary:

  | Method | Path | What it does |
  | --- | --- | --- |
  | `POST` | `/api/expenses/import` | Upload a CSV as form field `file`; rows without a category are categorised automatically |
  | `GET` | `/api/expenses/summary` | Totals by category and by month; optional `from` / `to` dates |

  The CSV needs `date`, `description` and `amount` columns (common bank names
  such as `Transaction Date` or `Details` also work) and may have `category`.
  Dates are `YYYY-MM-DD` or `DD/MM/YYYY`. If amounts have both signs, negative
  ones are treated as spending and positive ones (income, refunds) are skipped.
  A row identical to an expense already stored is skipped, so importing the
  same statement twice adds nothing. If any row is invalid, nothing is imported
  and the response lists the bad lines. Limits: 1 MB, 5000 rows.
- Market data for bitcoin, ethereum and solana in US dollars:

  | Method | Path | What it does |
  | --- | --- | --- |
  | `GET` | `/api/market/prices` | Current price and 24 h change |
  | `GET` | `/api/market/history/<asset>?days=90` | Daily prices, 1–365 days; asset by id or ticker (`btc`) |

  `MARKET_DATA_MODE=live` (the default) calls the free CoinGecko API, which
  needs no key; responses are cached for a minute (prices) or 15 minutes
  (history). **The live mode has not yet been run against the real API**: it
  was built where CoinGecko is unreachable, and is tested only against
  CoinGecko's documented response format. `MARKET_DATA_MODE=fixtures` serves
  **synthetic, made-up prices** from `backend/app/data/market_fixtures/` so the
  app and tests work offline; they are not real market history.
- A rule-based buy / sell / hold signal per asset, `GET /api/signals/<asset>`
  (for example `/api/signals/btc`). Four textbook indicator rules each vote
  +1, 0 or -1, and the votes are added up: 20- vs 50-day moving average
  (trend), price vs 20-day exponential average, 14-day momentum, and 14-day
  RSI. A score of 2 or more is "buy", -2 or less is "sell", anything else is
  "hold". The response shows every indicator value and each rule's vote with a
  one-line explanation. The rules and thresholds are standard textbook
  defaults; they have **not been backtested** and say nothing about future
  prices. In fixtures mode the signal is computed from the synthetic prices,
  so it describes made-up data.

- A machine-learning layer in the same response (`ml`): a logistic regression
  that estimates the chance that tomorrow's price closes higher than today's.
  It is trained on up to a year of daily prices and scored on the most recent
  quarter, which it never saw during training. The response shows that score
  next to a naive baseline (always guessing the direction that was most common
  in training) and a p-value. The model only gets a vote in the buy / sell /
  hold score if it beat the baseline on those held-out days (p < 0.05).
  **On the synthetic fixture prices the score carries no information**: they
  are a random walk, the model does not beat the baseline, it gets no vote,
  and the response says so. No accuracy on real markets has been measured.

  > **Not financial advice.** Every signal response, including errors,
  > carries this disclaimer. Do not trade on these signals.
- Configuration from environment variables (see `.env.example`).
- A pytest suite (140 tests).

Not built yet: the front end. The planned steps and the
decisions taken so far are in [PLAN.md](PLAN.md).

## Run it

Requires Python 3.11+.

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt

cd backend
../.venv/bin/pytest                       # run the tests
../.venv/bin/flask --app wsgi run         # serve on http://localhost:5000
curl http://localhost:5000/api/health
```

Example:

```bash
curl -X POST http://localhost:5000/api/expenses \
  -H 'Content-Type: application/json' \
  -d '{"description": "Groceries", "amount": 23.40, "category": "food"}'
curl -X POST http://localhost:5000/api/expenses/classify \
  -H 'Content-Type: application/json' -d '{"description": "Netflix"}'
curl -F file=@statement.csv http://localhost:5000/api/expenses/import
curl http://localhost:5000/api/expenses/summary

# Offline, with synthetic prices:
MARKET_DATA_MODE=fixtures ../.venv/bin/flask --app wsgi run
curl http://localhost:5000/api/market/history/btc?days=7
curl http://localhost:5000/api/signals/btc
```

## Test gate for Claude Code sessions

This repo is being built with Claude Code. `.claude/settings.json` registers a
Stop hook, `.claude/hooks/run-tests.sh`, that runs the test suite whenever a
Claude Code turn is about to end and sends Claude back to work if a test fails.
It only affects Claude Code sessions in this repo; it is not a git hook or CI.
You can run the same check by hand:

```bash
.claude/hooks/run-tests.sh < /dev/null; echo "exit $?"   # 0 = passing, 2 = failing
```

## Credits

The Claude Code skills in `.claude/skills/` (`test-driven-development`,
`verification-before-completion`, `systematic-debugging`) are copied unchanged
from [obra/superpowers](https://github.com/obra/superpowers) by Jesse Vincent,
MIT licensed; the licence is in `.claude/skills/SUPERPOWERS-LICENSE`. They guide
how Claude Code works on this repo and are not part of the application.
