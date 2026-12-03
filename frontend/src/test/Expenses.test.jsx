import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '../App'
import created from './fixtures/created.json'
import createErrors from './fixtures/create_errors.json'
import empty from './fixtures/expenses_empty.json'
import importOk from './fixtures/import_ok.json'
import importRowErrors from './fixtures/import_row_errors.json'
import list5 from './fixtures/expenses_after_add.json'
import list4 from './fixtures/expenses_after_delete.json'
import summary from './fixtures/summary.json'
import summary4 from './fixtures/summary_after_delete.json'
import summaryEmpty from './fixtures/summary_empty.json'
import { installFetch, recorded } from './fakeApi'

const LIST = '/api/expenses'
const SUMMARY = '/api/expenses/summary'

async function openExpenses(routes) {
  const fetchMock = installFetch({ ...recorded, ...routes })
  render(<App />)
  await userEvent.click(screen.getByRole('tab', { name: /expenses/i }))
  return fetchMock
}

const table = () => screen.getByRole('table', { name: /expenses/i })
const bodyRows = () => within(table()).getAllByRole('row').slice(1)

describe('expenses page', () => {
  it('lists expenses newest first and marks automatic categories', async () => {
    await openExpenses({ [LIST]: list5, [SUMMARY]: summary })
    await screen.findByText('Coffee with friends')
    const rows = bodyRows()
    expect(rows).toHaveLength(5)
    expect(rows[0]).toHaveTextContent('2026-11-07')
    expect(rows[0]).toHaveTextContent('$4.50')
    expect(within(rows[0]).getByText('food')).toBeInTheDocument()
    expect(within(rows[0]).getByText(/auto/i)).toBeInTheDocument()
  })

  it('shows an empty state', async () => {
    await openExpenses({ [LIST]: empty, [SUMMARY]: summaryEmpty })
    expect(await screen.findByText(/no expenses yet/i)).toBeInTheDocument()
  })

  it('adds an expense, leaving the category to the classifier when blank', async () => {
    const fetchMock = await openExpenses({
      [LIST]: [list4, list5],
      [SUMMARY]: [summary4, summary],
      'POST /api/expenses': { status: 201, body: created },
    })
    await screen.findByText('Monthly rent')
    await userEvent.type(screen.getByLabelText(/description/i), 'Coffee with friends')
    await userEvent.type(screen.getByLabelText(/amount/i), '4.50')
    const date = screen.getByLabelText(/date/i)
    await userEvent.clear(date)
    await userEvent.type(date, '2026-11-07')
    await userEvent.click(screen.getByRole('button', { name: /add expense/i }))
    await screen.findByText('Coffee with friends')
    const post = fetchMock.mock.calls.find(([, o]) => o?.method === 'POST')
    expect(JSON.parse(post[1].body)).toEqual({ description: 'Coffee with friends', amount: 4.5, date: '2026-11-07' })
    expect(screen.getByRole('status')).toHaveTextContent(/added .*food/i)
    expect(screen.getByLabelText(/description/i)).toHaveValue('')
  })

  it("shows the server's message next to each invalid field", async () => {
    await openExpenses({
      [LIST]: list4,
      [SUMMARY]: summary4,
      'POST /api/expenses': { status: 400, body: createErrors },
    })
    await screen.findByText('Monthly rent')
    await userEvent.type(screen.getByLabelText(/amount/i), '-1')
    await userEvent.click(screen.getByRole('button', { name: /add expense/i }))
    expect(await screen.findByText(createErrors.errors.amount)).toBeInTheDocument()
    expect(screen.getByLabelText(/amount/i)).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByLabelText(/description/i)).toHaveAccessibleDescription(createErrors.errors.description)
  })

  it('deletes an expense', async () => {
    const fetchMock = await openExpenses({
      [LIST]: [list5, list4],
      [SUMMARY]: [summary, summary4],
      'DELETE /api/expenses/5': { status: 204, body: undefined },
    })
    await screen.findByText('Coffee with friends')
    await userEvent.click(screen.getByRole('button', { name: 'Delete Coffee with friends' }))
    await waitFor(() => expect(screen.queryByText('Coffee with friends')).not.toBeInTheDocument())
    expect(fetchMock).toHaveBeenCalledWith('/api/expenses/5', expect.objectContaining({ method: 'DELETE' }))
    expect(bodyRows()).toHaveLength(4)
  })

  it('imports a CSV and reports what happened', async () => {
    const fetchMock = await openExpenses({
      [LIST]: [empty, list4],
      [SUMMARY]: [summaryEmpty, summary4],
      'POST /api/expenses/import': { status: 201, body: importOk },
    })
    await screen.findByText(/no expenses yet/i)
    const file = new File(['Transaction Date,Details,Amount\n'], 'statement.csv', { type: 'text/csv' })
    await userEvent.upload(screen.getByLabelText(/bank statement \(csv\)/i), file)
    await userEvent.click(screen.getByRole('button', { name: /import/i }))
    await screen.findByText('Monthly rent')
    expect(screen.getByRole('status')).toHaveTextContent('Imported 4. Skipped 1 income row and 0 duplicates.')
    expect(fetchMock).toHaveBeenCalledWith('/api/expenses/import', expect.objectContaining({ method: 'POST' }))
  })

  it('lists each bad line when an import is rejected', async () => {
    await openExpenses({
      [LIST]: empty,
      [SUMMARY]: summaryEmpty,
      'POST /api/expenses/import': { status: 400, body: importRowErrors },
    })
    await screen.findByText(/no expenses yet/i)
    await userEvent.upload(screen.getByLabelText(/bank statement \(csv\)/i), new File(['x'], 'bad.csv'))
    await userEvent.click(screen.getByRole('button', { name: /import/i }))
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(/no rows were imported/i)
    expect(alert).toHaveTextContent('Line 3: date must be YYYY-MM-DD or DD/MM/YYYY')
    expect(alert).toHaveTextContent('Line 4: description is empty')
  })

  it('summarises spending by category, largest first, with a table view', async () => {
    await openExpenses({ [LIST]: list5, [SUMMARY]: summary })
    const region = await screen.findByRole('region', { name: /spending by category/i })
    expect(within(region).getByText('$524.16')).toBeInTheDocument() // total
    const bars = within(region).getAllByTestId('category-bar')
    expect(bars.map((b) => b.getAttribute('data-category'))).toEqual(
      summary.by_category.map((c) => c.category),
    )
    // Bar length is proportional to the amount: housing (450) is the longest.
    const widths = bars.map((b) => Number(b.getAttribute('width')))
    expect(widths[0]).toBe(Math.max(...widths))
    expect(widths[1] / widths[0]).toBeCloseTo(34.27 / 450, 2)
    const chart = within(region).getByRole('img', { name: /spending by category/i })
    expect(within(chart).getByText('$450.00')).toBeInTheDocument() // value at the bar tip
    const tableRows = within(region).getAllByRole('row', { hidden: true })
    expect(tableRows).toHaveLength(summary.by_category.length + 1)
  })

  it('keeps the disclaimer on screen on the expenses tab', async () => {
    await openExpenses({ [LIST]: list5, [SUMMARY]: summary })
    expect(screen.getByRole('note', { name: /disclaimer/i })).toBeInTheDocument()
  })
})
