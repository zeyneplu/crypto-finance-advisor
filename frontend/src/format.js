export const usd = (n) =>
  '$' + n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

export const pct = (fraction) => `${(fraction * 100).toFixed(1)}%`

export const signed = (n) => (n > 0 ? `+${n}` : `${n}`)

// Compact axis ticks: in full under 10,000, compact (10K) above.
export const tick = (n) =>
  Math.abs(n) >= 10000
    ? `$${(n / 1000).toLocaleString('en-US', { maximumFractionDigits: 1 })}K`
    : `$${n.toLocaleString('en-US', { maximumFractionDigits: n < 10 ? 2 : 0 })}`
