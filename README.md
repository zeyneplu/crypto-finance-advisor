# crypto-finance-advisor

[![CI](https://github.com/zeyneplu/crypto-finance-advisor/actions/workflows/ci.yml/badge.svg?branch=build)](https://github.com/zeyneplu/crypto-finance-advisor/actions/workflows/ci.yml)

A student portfolio project: a full-stack web app (Flask + React) that gives
buy / sell / hold signals for three crypto assets and tracks personal expenses.

> **Educational only — not financial advice.** The signals come from textbook
> indicator rules and a small machine-learning model. Nothing this project
> outputs should be used to make investment decisions.

## Status, plainly

- **Runs locally only.** Nothing is deployed, and there are no users.
- **Live market data has not been tested against the real API.** The app was
  built where the CoinGecko API could not be reached. The live mode is
  written against CoinGecko's documented response format, but has never
  parsed a real response. Everything below was checked with **synthetic
  prices** (a seeded random walk), and the UI shows a warning banner whenever
  it is using them.
- **The ML score is unmeasured on real data.** On the synthetic prices the
  model does not beat a naive baseline, as expected for a random walk, so it
  is shown but gets no vote. No accuracy or return on any real market has been
  measured or is claimed.
- **The rule-based signals have not been backtested.** The thresholds are
  common textbook defaults.

## Screenshots

Both screenshots show **synthetic data**: made-up prices from the offline
fixtures, and expenses imported from `docs/sample-statement.csv`, which is an
invented statement.

![Signals tab, running on synthetic prices](docs/screenshot-signals.png)

![Expenses tab after importing the invented sample statement](docs/screenshot-expenses.png)

## What it does

### Signals tab

- Pick BTC, ETH or SOL to see a 90-day price chart. Hover, or focus the chart
  and use the arrow keys, to read values; there is also a data-table view.
- **Buy / sell / hold signal.** Four indicator rules each vote +1, 0 or -1, and
  the votes are added up:
  - trend: the 20-day vs the 50-day moving average;
  - price vs its 20-day exponential average;
  - 14-day momentum outside ±5 %;
  - 14-day RSI, read contrarian: overbought votes sell, oversold votes buy.

  A score of +2 or more is "buy", -2 or less is "sell", anything else is
  "hold". Each rule's vote is shown with a one-line explanation.
- **Machine-learning panel.** A logistic regression estimates the chance that
  the next day closes higher.
  - It is trained on up to a year of daily prices, in time order, and scored
    on the most recent quarter, which it never saw.
  - That hold-out accuracy is only ever shown **next to a naive baseline**
    (always guessing the direction most common in training) and a p-value.
  - The model may vote in the signal only if it beat the baseline with
    p < 0.05.

### Expenses tab

- Add an expense. Leave the category blank and a small text classifier picks
  one (shown with an "auto" tag). Invalid input shows the server's message
  under the field.
- Import a bank-statement CSV.
  - It needs `date`, `description` and `amount` columns; common bank names
    such as `Transaction Date` or `Details` also work. Dates are `YYYY-MM-DD`
    or `DD/MM/YYYY`.
  - If amounts have both signs, negative ones are spending and positive ones
    (income, refunds) are skipped.
  - Rows already stored are skipped, so importing the same file twice adds
    nothing.
  - One bad line rejects the whole file, and the page lists the bad lines.
- Delete expenses (immediately; there is no undo).
- Spending by category: the total, a bar chart, and a table view.

The not-financial-advice notice is on screen on both tabs in every state. Both
tabs work in light and dark mode and at phone width.

The expense classifier is trained on about 150 hand-written example
descriptions (`backend/app/data/expense_seed.csv`). On 21 descriptions it was
not trained on, it got 17 right. That set was also looked at while writing the
training data, so expect mistakes; you can always set the category yourself.

## Run it

Tested with Python 3.13 and Node 22 (the versions CI uses); older versions
are untested. One command sets everything up on first run and starts both
servers:

```bash
./scripts/dev.sh --fixtures   # offline, synthetic prices (works anywhere)
./scripts/dev.sh              # live prices from the free CoinGecko API (no key needed)
```

Then open http://localhost:5173. The API is on http://localhost:5000, and
Ctrl-C stops both servers. Try the import with `docs/sample-statement.csv`.

Configuration is read from environment variables, or from a `.env` file in
the repository root; see `.env.example`. No API keys or secrets are needed.

## Tests

```bash
cd backend && ../.venv/bin/python -m pytest      # 140 tests
cd frontend && npm test                          # 35 tests
```

- The backend tests run offline. Market data comes from the synthetic
  fixtures, and the live CoinGecko client is tested with a fake network call
  that returns payloads in CoinGecko's documented format.
- The frontend tests fake only `fetch`, serving responses recorded from the
  real backend.
- GitHub Actions (`.github/workflows/ci.yml`) runs both suites and the
  frontend build on every push to `main` or `build`, and on pull requests.

## API

All responses are JSON. Every signal response, errors included, carries a
`disclaimer` field.

| Method | Path | What it does |
| --- | --- | --- |
| `GET` | `/api/health` | Status and market-data mode |
| `GET` | `/api/signals/<asset>` | Signal, indicators, each rule's vote, and the ML block (`ml`) with hold-out accuracy, baseline and p-value |
| `GET` | `/api/market/prices` | Current price and 24 h change for BTC, ETH, SOL |
| `GET` | `/api/market/history/<asset>?days=90` | Daily prices, 1–365 days; asset by id (`bitcoin`) or ticker (`btc`) |
| `GET` | `/api/expenses` | List expenses, newest first |
| `POST` | `/api/expenses` | Create; `description` and `amount` required, `category` and `date` optional |
| `GET` / `PUT` / `DELETE` | `/api/expenses/<id>` | Fetch, partially update, delete |
| `POST` | `/api/expenses/classify` | Suggest a category for `{"description": ...}` without saving |
| `POST` | `/api/expenses/import` | Upload a CSV as form field `file` (max 1 MB, 5000 rows) |
| `GET` | `/api/expenses/summary?from=&to=` | Totals by category and by month |

Invalid input returns `400` with a message per field. If the market API
fails, the server returns `502`, and the response does not include the
underlying error.

## How it is built

- **Backend.**
  - Flask app factory, SQLite through the standard-library `sqlite3`, and
    money stored as integer cents.
  - scikit-learn for both the expense classifier and the price-direction
    model. Both are trained in-process, so no model files are stored.
  - Market data uses the standard-library `urllib`, with a short in-memory
    cache.
- **Frontend.** React 18 + Vite 5 with plain CSS. The charts are hand-written
  SVG with no chart library.
- **Decisions and trade-offs.** [PLAN.md](PLAN.md) records them, with the
  measured numbers behind them, and the build steps.

This project grew out of an earlier attempt,
[zeyneplu/finance-tracker](https://github.com/zeyneplu/finance-tracker),
which had the expense-classifier idea. The code here is a rewrite.

## Test gate for Claude Code sessions

This repo was built with Claude Code. `.claude/settings.json` registers a Stop
hook, `.claude/hooks/run-tests.sh`. It runs the backend tests, then the
frontend tests, whenever a Claude Code turn is about to end, and sends Claude
back to work if any fail. It affects only Claude Code sessions; it is not a git
hook. To run the same check by hand:

```bash
.claude/hooks/run-tests.sh < /dev/null; echo "exit $?"   # 0 = passing, 2 = failing
```

## Credits

The Claude Code skills in `.claude/skills/` (`test-driven-development`,
`verification-before-completion`, `systematic-debugging`) are copied unchanged
from [obra/superpowers](https://github.com/obra/superpowers) by Jesse Vincent,
MIT licensed; the licence is in `.claude/skills/SUPERPOWERS-LICENSE`. They
guide how Claude Code works on this repo and are not part of the application.
