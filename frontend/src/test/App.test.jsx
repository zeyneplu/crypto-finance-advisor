import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '../App'
import { clone, installFetch, recorded } from './fakeApi'

const BTC = '/api/signals/btc'

function withSignal(change) {
  const routes = { ...recorded, [BTC]: clone(recorded[BTC]) }
  change(routes[BTC])
  return routes
}

const disclaimer = () => screen.getByRole('note', { name: /disclaimer/i })

describe('signals dashboard', () => {
  it('shows the not-financial-advice notice before any data arrives', () => {
    installFetch({}) // nothing resolves usefully
    render(<App />)
    expect(disclaimer()).toHaveTextContent(/not financial advice/i)
  })

  it('keeps the notice visible after the data loads', async () => {
    installFetch()
    render(<App />)
    await screen.findByText('BUY')
    expect(disclaimer()).toHaveTextContent(/not financial advice/i)
  })

  it('shows the signal, its score and every rule with its explanation', async () => {
    installFetch()
    render(<App />)
    const card = await screen.findByRole('region', { name: /signal/i })
    expect(within(card).getByText('BUY')).toBeInTheDocument()
    expect(within(card).getByText(/score \+2/i)).toBeInTheDocument()
    for (const reason of recorded[BTC].reasons) {
      expect(within(card).getByText(reason.explanation)).toBeInTheDocument()
    }
  })

  it('warns that prices are synthetic in fixtures mode', async () => {
    installFetch()
    render(<App />)
    const banner = await screen.findByRole('alert', { name: /synthetic/i })
    expect(banner).toHaveTextContent(/made-up prices/i)
  })

  it('shows no synthetic warning for live data', async () => {
    const routes = withSignal((s) => (s.source = 'coingecko'))
    const history = '/api/market/history/btc?days=90'
    routes[history] = { ...clone(recorded[history]), source: 'coingecko' }
    installFetch(routes)
    render(<App />)
    await screen.findByText('BUY')
    expect(screen.queryByRole('alert', { name: /synthetic/i })).not.toBeInTheDocument()
  })

  it('shows the ML hold-out score beside its baseline, never alone', async () => {
    installFetch()
    render(<App />)
    const ml = await screen.findByRole('region', { name: /machine learning/i })
    const comparison = within(ml).getByTestId('holdout-comparison')
    // 0.570 and 0.557 from the recorded response, as percentages, in one statement.
    expect(comparison).toHaveTextContent('57.0%')
    expect(comparison).toHaveTextContent('55.7%')
    expect(comparison).toHaveTextContent(/baseline/i)
    expect(within(ml).getAllByText(/57\.0%/)).toHaveLength(1) // not repeated elsewhere on its own
    expect(ml).toHaveTextContent(/not counted/i)
    expect(ml).toHaveTextContent(/carries no information/i)
  })

  it('says when the model does count towards the signal', async () => {
    installFetch(withSignal((s) => (s.ml.counted_in_signal = true)))
    render(<App />)
    const ml = await screen.findByRole('region', { name: /machine learning/i })
    expect(ml).toHaveTextContent(/counted in the signal/i)
  })

  it('handles a response without an ML hold-out', async () => {
    installFetch(
      withSignal((s) => {
        s.ml = { counted_in_signal: false, note: 'not enough history for the ML layer: need 150 days, have 80' }
      }),
    )
    render(<App />)
    const ml = await screen.findByRole('region', { name: /machine learning/i })
    expect(ml).toHaveTextContent(/not enough history/i)
    expect(within(ml).queryByTestId('holdout-comparison')).not.toBeInTheDocument()
  })

  it('switches asset and loads its data', async () => {
    const fetchMock = installFetch()
    render(<App />)
    await screen.findByText('BUY')
    await userEvent.click(screen.getByRole('button', { name: /ETH/ }))
    await screen.findByText('HOLD')
    expect(fetchMock).toHaveBeenCalledWith('/api/signals/eth', expect.anything())
    expect(fetchMock).toHaveBeenCalledWith('/api/market/history/eth?days=90', expect.anything())
    expect(screen.getByRole('button', { name: /ETH/ })).toHaveAttribute('aria-pressed', 'true')
  })

  it('shows the error and keeps the notice when the backend fails', async () => {
    installFetch({ ...recorded, [BTC]: { status: 502, body: { error: 'market data is unavailable right now' } } })
    render(<App />)
    expect(await screen.findByText(/market data is unavailable right now/i)).toBeInTheDocument()
    expect(disclaimer()).toHaveTextContent(/not financial advice/i)
  })
})
