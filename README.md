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
- Configuration from environment variables (see `.env.example`).
- A pytest suite (35 tests).

Not built yet: signals, market data, the ML layer, automatic expense
categorisation and import, and the front end. The planned steps and the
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
curl http://localhost:5000/api/expenses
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
