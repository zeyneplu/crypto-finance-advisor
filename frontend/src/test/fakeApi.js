// Stands in for the Flask API at the network boundary only: serves the
// responses recorded from the real backend (fixtures mode) in ./fixtures.
import { vi } from 'vitest'
import signalBtc from './fixtures/signal_btc.json'
import signalEth from './fixtures/signal_eth.json'
import historyBtc from './fixtures/history_btc.json'
import historyEth from './fixtures/history_eth.json'

export const recorded = {
  '/api/signals/btc': signalBtc,
  '/api/signals/eth': signalEth,
  '/api/market/history/btc?days=90': historyBtc,
  '/api/market/history/eth?days=90': historyEth,
}

export const clone = (x) => JSON.parse(JSON.stringify(x))

function respond(status, body) {
  return Promise.resolve({
    ok: status < 400,
    status,
    json: () => (body === undefined ? Promise.reject(new SyntaxError('no body')) : Promise.resolve(clone(body))),
  })
}

// routes: "url" (GET) or "METHOD url" -> body | {status, body} | Error,
// or an array of those, served in order (the last one repeats).
export function installFetch(routes = recorded) {
  const served = {}
  const fetchMock = vi.fn((url, options = {}) => {
    const method = (options.method || 'GET').toUpperCase()
    const key = method === 'GET' && url in routes ? url : `${method} ${url}`
    let route = routes[key]
    if (Array.isArray(route)) {
      const i = served[key] || 0
      served[key] = i + 1
      route = route[Math.min(i, route.length - 1)]
    }
    if (route === undefined) return respond(404, { error: `no fake route for ${key}` })
    if (route instanceof Error) return Promise.reject(route)
    if (route && route.status) return respond(route.status, route.body)
    return respond(200, route)
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}
