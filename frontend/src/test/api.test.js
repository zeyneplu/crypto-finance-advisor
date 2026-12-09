import { describe, expect, it } from 'vitest'
import { getHistory, getSignal } from '../api'
import { installFetch, recorded } from './fakeApi'

describe('api client', () => {
  it('fetches a signal from the backend path', async () => {
    const fetchMock = installFetch()
    const body = await getSignal('btc')
    expect(fetchMock).toHaveBeenCalledWith('/api/signals/btc', expect.anything())
    expect(body.signal).toBe(recorded['/api/signals/btc'].signal)
  })

  it('fetches 90 days of history by default', async () => {
    const fetchMock = installFetch()
    const body = await getHistory('eth')
    expect(fetchMock).toHaveBeenCalledWith('/api/market/history/eth?days=90', expect.anything())
    expect(body.points).toHaveLength(90)
  })

  it("surfaces the server's error message", async () => {
    installFetch({ '/api/signals/btc': { status: 502, body: { error: 'market data is unavailable right now' } } })
    await expect(getSignal('btc')).rejects.toThrow('market data is unavailable right now')
  })

  it('explains a network failure in plain words', async () => {
    installFetch({ '/api/signals/btc': new TypeError('Failed to fetch') })
    await expect(getSignal('btc')).rejects.toThrow(/cannot reach the backend/i)
  })
})
