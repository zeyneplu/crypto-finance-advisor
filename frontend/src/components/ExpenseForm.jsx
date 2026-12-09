import { useState } from 'react'

// The user's local calendar date (toISOString would give the UTC date, which
// is a different day for part of every day outside UTC).
function today() {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
const blank = () => ({ description: '', amount: '', date: today(), category: '' })

function Field({ id, label, error, children }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children}
      {error && (
        <span className="field-error" id={`${id}-error`}>
          {error}
        </span>
      )}
    </div>
  )
}

export default function ExpenseForm({ onSubmit }) {
  const [values, setValues] = useState(blank)
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)

  const set = (name) => (e) => setValues((v) => ({ ...v, [name]: e.target.value }))
  const inputProps = (name) => ({
    id: `expense-${name}`,
    value: values[name],
    onChange: set(name),
    'aria-invalid': errors[name] ? 'true' : undefined,
    'aria-describedby': errors[name] ? `expense-${name}-error` : undefined,
  })

  async function submit(e) {
    e.preventDefault()
    const expense = {
      description: values.description,
      amount: values.amount === '' ? undefined : Number(values.amount),
      date: values.date,
    }
    if (values.category.trim()) expense.category = values.category.trim()
    setBusy(true)
    try {
      await onSubmit(expense)
      setValues(blank())
      setErrors({})
    } catch (err) {
      setErrors(err.fields || {})
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="expense-form" onSubmit={submit} noValidate>
      <Field id="expense-description" label="Description" error={errors.description}>
        <input type="text" maxLength={200} {...inputProps('description')} />
      </Field>
      <Field id="expense-amount" label="Amount (USD)" error={errors.amount}>
        <input type="number" step="0.01" min="0.01" inputMode="decimal" {...inputProps('amount')} />
      </Field>
      <Field id="expense-date" label="Date" error={errors.date}>
        <input type="date" {...inputProps('date')} />
      </Field>
      <Field id="expense-category" label="Category (optional)" error={errors.category}>
        <input type="text" maxLength={50} placeholder="leave blank to auto-categorise" {...inputProps('category')} />
      </Field>
      <button type="submit" disabled={busy}>
        Add expense
      </button>
    </form>
  )
}
