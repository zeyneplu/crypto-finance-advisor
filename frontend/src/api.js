// Thin client for the Flask API. In development Vite forwards /api to Flask.

export class ApiError extends Error {
  constructor(message, { status, fields, rows } = {}) {
    super(message)
    this.status = status
    this.fields = fields // per-field messages from a 400, e.g. { amount: "must be greater than 0" }
    this.rows = rows // per-line messages from a rejected CSV import
  }
}

async function request(path, { method = 'GET', json, form } = {}) {
  const options = { method, headers: { Accept: 'application/json' } }
  if (json !== undefined) {
    options.headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(json)
  }
  if (form !== undefined) options.body = form // the browser sets the multipart boundary
  let response
  try {
    response = await fetch(path, options)
  } catch {
    throw new ApiError('Cannot reach the backend. Is the Flask server running on port 5000?')
  }
  if (response.status === 204) return undefined
  let body = null
  try {
    body = await response.json()
  } catch {
    // no or invalid JSON: handled below
  }
  if (!response.ok) {
    const message =
      body?.error ||
      (body?.errors ? 'Please fix the highlighted fields.' : `The backend answered with status ${response.status}.`)
    throw new ApiError(message, { status: response.status, fields: body?.errors, rows: body?.row_errors })
  }
  return body
}

export const getSignal = (asset) => request(`/api/signals/${encodeURIComponent(asset)}`)

export const getHistory = (asset, days = 90) =>
  request(`/api/market/history/${encodeURIComponent(asset)}?days=${days}`)

export const listExpenses = () => request('/api/expenses')

export const getSummary = () => request('/api/expenses/summary')

export const createExpense = (expense) => request('/api/expenses', { method: 'POST', json: expense })

export const deleteExpense = (id) => request(`/api/expenses/${id}`, { method: 'DELETE' })

export function importCsv(file) {
  const form = new FormData()
  form.append('file', file)
  return request('/api/expenses/import', { method: 'POST', form })
}
