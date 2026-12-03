import { useCallback, useEffect, useState } from 'react'
import { createExpense, deleteExpense, getSummary, importCsv, listExpenses } from '../api'
import { usd } from '../format'
import ExpenseForm from './ExpenseForm'
import SpendingChart from './SpendingChart'

const plural = (n, word, many = `${word}s`) => `${n} ${n === 1 ? word : many}`

export default function ExpensesPage() {
  const [expenses, setExpenses] = useState(null)
  const [summary, setSummary] = useState(null)
  const [status, setStatus] = useState('')
  const [problem, setProblem] = useState(null) // { message, rows? }
  const [file, setFile] = useState(null)

  const load = useCallback(async () => {
    try {
      const [list, sum] = await Promise.all([listExpenses(), getSummary()])
      setExpenses(list.expenses)
      setSummary(sum)
    } catch (err) {
      setProblem({ message: err.message })
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  async function add(expense) {
    setProblem(null)
    try {
      const saved = await createExpense(expense)
      const how = saved.category_source === 'auto' ? ' (automatic)' : ''
      setStatus(`Added "${saved.description}" as ${saved.category ?? 'uncategorised'}${how}.`)
      await load()
    } catch (err) {
      setStatus('')
      if (!err.fields) setProblem({ message: err.message })
      throw err // the form shows per-field messages
    }
  }

  async function remove(expense) {
    setProblem(null)
    try {
      await deleteExpense(expense.id)
      setStatus(`Deleted "${expense.description}".`)
      await load()
    } catch (err) {
      setProblem({ message: err.message })
    }
  }

  async function upload(e) {
    e.preventDefault()
    if (!file) return
    setProblem(null)
    setStatus('')
    try {
      const r = await importCsv(file)
      setStatus(
        `Imported ${r.imported}. Skipped ${plural(r.skipped_income, 'income row')} and ${plural(r.skipped_duplicates, 'duplicate')}.`,
      )
      e.target.reset()
      setFile(null)
      await load()
    } catch (err) {
      setProblem({ message: err.message, rows: err.rows })
    }
  }

  return (
    <div className="expenses">
      <p role="status" className="status">
        {status}
      </p>
      {problem && (
        <div className="error" role="alert">
          <p>{problem.message}</p>
          {problem.rows && (
            <ul>
              {Object.entries(problem.rows).map(([line, message]) => (
                <li key={line}>
                  Line {line}: {message}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="expense-grid">
        <section className="card" aria-labelledby="add-heading">
          <h2 id="add-heading">Add an expense</h2>
          <ExpenseForm onSubmit={add} />
        </section>

        <section className="card" aria-labelledby="import-heading">
          <h2 id="import-heading">Import a bank statement</h2>
          <form onSubmit={upload}>
            <div className="field">
              <label htmlFor="statement">Bank statement (CSV)</label>
              <input id="statement" type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files[0] || null)} />
            </div>
            <p className="muted small">
              Needs date, description and amount columns. Negative amounts are spending; positive ones
              (income, refunds) are skipped, as are rows already stored. One bad line rejects the file.
            </p>
            <button type="submit" disabled={!file}>
              Import
            </button>
          </form>
        </section>

        <section className="card wide" aria-labelledby="summary-heading">
          <h2 id="summary-heading">Spending by category</h2>
          {summary && summary.count > 0 ? (
            <>
              <p className="total">
                <span className="muted">Total</span> <strong>{usd(summary.total)}</strong>{' '}
                <span className="muted">across {plural(summary.count, 'expense')}</span>
              </p>
              <SpendingChart categories={summary.by_category} />
            </>
          ) : (
            <p className="muted">Nothing to summarise yet.</p>
          )}
        </section>

        <section className="card wide" aria-labelledby="list-heading">
          <h2 id="list-heading">Expenses</h2>
          {expenses === null ? (
            <p className="muted">Loading…</p>
          ) : expenses.length === 0 ? (
            <p className="muted">No expenses yet. Add one above or import a bank statement.</p>
          ) : (
            <div className="table-scroll">
              <table className="expense-table" aria-labelledby="list-heading">
                <thead>
                  <tr>
                    <th scope="col">Date</th>
                    <th scope="col">Description</th>
                    <th scope="col">Category</th>
                    <th scope="col" className="num">
                      Amount
                    </th>
                    <th scope="col">
                      <span className="visually-hidden">Actions</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {expenses.map((e) => (
                    <tr key={e.id}>
                      <td>{e.date}</td>
                      <td>{e.description}</td>
                      <td>
                        {e.category ?? <span className="muted">uncategorised</span>}
                        {e.category_source === 'auto' && (
                          <span className="badge" title="Chosen automatically by the classifier">
                            auto
                          </span>
                        )}
                      </td>
                      <td className="num">{usd(e.amount)}</td>
                      <td>
                        <button
                          type="button"
                          className="link-button"
                          aria-label={`Delete ${e.description}`}
                          onClick={() => remove(e)}
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
