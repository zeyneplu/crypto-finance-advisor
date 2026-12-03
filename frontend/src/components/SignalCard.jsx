import { signed, usd } from '../format'

const VOTE_LABEL = { 1: 'votes buy', 0: 'no vote', '-1': 'votes sell' }

export default function SignalCard({ signal }) {
  return (
    <section className="card" aria-labelledby="signal-heading">
      <h2 id="signal-heading">Signal</h2>
      <p className="signal-line">
        <span className={`signal signal-${signal.signal}`}>{signal.signal.toUpperCase()}</span>
        <span className="muted">Score {signed(signal.score)}</span>
      </p>
      <p className="muted">
        {signal.symbol} {usd(signal.price)} on {signal.as_of}. Buy at a score of +2 or more, sell
        at -2 or less, otherwise hold.
      </p>
      <ul className="reasons">
        {signal.reasons.map((r) => (
          <li key={r.rule}>
            <span className={`vote vote-${r.vote}`} aria-label={VOTE_LABEL[r.vote]}>
              {signed(r.vote)}
            </span>
            <span>{r.explanation}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
