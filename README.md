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
- Configuration from environment variables (see `.env.example`).
- A pytest suite (73 tests).

Not built yet: signals, market data, the ML layer and the front end. The planned steps and the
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
