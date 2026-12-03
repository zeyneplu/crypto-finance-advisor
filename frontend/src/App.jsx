import { useEffect, useState } from 'react'
import { getHistory, getSignal } from './api'
import Disclaimer from './components/Disclaimer'
import ExpensesPage from './components/ExpensesPage'
import MlPanel from './components/MlPanel'
import PriceChart from './components/PriceChart'
import SignalCard from './components/SignalCard'
import SyntheticBanner from './components/SyntheticBanner'

const ASSETS = [
  { key: 'btc', label: 'BTC', name: 'Bitcoin' },
  { key: 'eth', label: 'ETH', name: 'Ethereum' },
  { key: 'sol', label: 'SOL', name: 'Solana' },
]

export function SignalsPage() {
  const [asset, setAsset] = useState('btc')
  const [data, setData] = useState(null) // { signal, history }
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let current = true
    setLoading(true)
    setError(null)
    Promise.all([getSignal(asset), getHistory(asset)])
      .then(([signal, history]) => current && setData({ signal, history }))
      .catch((err) => current && setError(err.message))
      .finally(() => current && setLoading(false))
    return () => {
      current = false
    }
  }, [asset])

  const synthetic = data && (data.signal.source === 'fixtures' || data.history.source === 'fixtures')

  return (
    <div>
      <div className="filters" role="group" aria-label="Asset">
        {ASSETS.map((a) => (
          <button
            key={a.key}
            type="button"
            aria-pressed={asset === a.key}
            onClick={() => setAsset(a.key)}
          >
            {a.label} <span className="muted">{a.name}</span>
          </button>
        ))}
      </div>

      {synthetic && <SyntheticBanner />}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!data && loading && <p className="muted">Loading…</p>}

      {data && (
        // While another asset loads, keep the previous view, dimmed.
        <main className={loading ? 'stale' : undefined} aria-busy={loading}>
          <section className="card wide" aria-labelledby="chart-heading">
            <h2 id="chart-heading">
              {data.history.symbol} price (USD)
            </h2>
            <PriceChart points={data.history.points} symbol={data.history.symbol} />
          </section>
          <SignalCard signal={data.signal} />
          {data.signal.ml && <MlPanel ml={data.signal.ml} />}
        </main>
      )}
    </div>
  )
}

const TABS = [
  { key: 'signals', label: 'Signals' },
  { key: 'expenses', label: 'Expenses' },
]

export default function App() {
  const [tab, setTab] = useState('signals')
  return (
    <div className="page">
      <header>
        <h1>Crypto Finance Advisor</h1>
        <p className="muted">Crypto buy / sell / hold signals and expense tracking. A student project.</p>
      </header>

      <Disclaimer />

      <div className="tabs" role="tablist" aria-label="Sections">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            id={`tab-${t.key}`}
            aria-selected={tab === t.key}
            aria-controls={`panel-${t.key}`}
            onClick={() => setTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === 'signals' ? <SignalsPage /> : <ExpensesPage />}
      </div>
    </div>
  )
}
