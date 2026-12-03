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
  return Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(clone(body)) })
}

// routes: url -> body | {status, body} | Error
export function installFetch(routes = recorded) {
  const fetchMock = vi.fn((url) => {
    const route = routes[url]
    if (route === undefined) return respond(404, { error: `no fake route for ${url}` })
    if (route instanceof Error) return Promise.reject(route)
    if (route && route.status) return respond(route.status, route.body)
    return respond(200, route)
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}
