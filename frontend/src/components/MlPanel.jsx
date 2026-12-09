import { pct } from '../format'

export default function MlPanel({ ml }) {
  const h = ml.holdout
  return (
    <section className="card" aria-labelledby="ml-heading">
      <h2 id="ml-heading">Machine learning prediction</h2>
      {h && (
        <>
          <p className="muted">
            Logistic regression estimate: {Math.round(ml.prob_up * 100)}% chance that the next
            day closes higher.
          </p>
          {/* The score is only ever shown next to its baseline. */}
          <p className="comparison" data-testid="holdout-comparison">
            Hold-out accuracy <strong>{pct(h.accuracy)}</strong> vs baseline{' '}
            <strong>{pct(h.baseline_accuracy)}</strong>
            <span className="muted">
              {' '}
              (always guessing the most common direction; p = {h.p_value}, {h.n_test} days
              held out, {h.test_start} to {h.test_end})
            </span>
          </p>
        </>
      )}
      <p>
        {ml.counted_in_signal
          ? 'Counted in the signal: it beat the baseline on held-out days.'
          : h
            ? 'Not counted in the signal: it did not beat the baseline on held-out days (p < 0.05 is required).'
            : 'Not counted in the signal.'}
      </p>
      {ml.note && <p className="note">{ml.note}</p>}
    </section>
  )
}
