// Thin client for the Flask API. In development Vite forwards /api to Flask.

async function getJson(path) {
  let response
  try {
    response = await fetch(path, { headers: { Accept: 'application/json' } })
  } catch {
    throw new Error('Cannot reach the backend. Is the Flask server running on port 5000?')
  }
  let body = null
  try {
    body = await response.json()
  } catch {
    // fall through: handled below
  }
  if (!response.ok) {
    throw new Error(body?.error || `The backend answered with status ${response.status}.`)
  }
  return body
}

export const getSignal = (asset) => getJson(`/api/signals/${encodeURIComponent(asset)}`)

export const getHistory = (asset, days = 90) =>
  getJson(`/api/market/history/${encodeURIComponent(asset)}?days=${days}`)
