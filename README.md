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
