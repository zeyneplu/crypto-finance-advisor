import { useRef } from 'react'
import { usd } from '../format'
import useWidth from '../useWidth'

// Horizontal bars, one measure (amount spent) so one hue; the category name
// sits beside each bar, so colour never carries identity. Bars are 20px thick
// with a 4px rounded data-end and a square baseline, value at the tip, and a
// table view underneath.
const BAR = 20
const GAP = 12
const LABEL_W = 120
const VALUE_W = 84

export default function SpendingChart({ categories }) {
  const frame = useRef(null)
  const width = useWidth(frame, 560, 280)
  const max = Math.max(...categories.map((c) => c.total), 0)
  const track = Math.max(40, width - LABEL_W - VALUE_W)
  const height = categories.length * (BAR + GAP)

  return (
    <figure className="chart">
      <div ref={frame}>
        <svg
          viewBox={`0 0 ${width} ${height}`}
          width="100%"
          role="img"
          aria-label={`Spending by category: ${categories.map((c) => `${c.category} ${usd(c.total)}`).join(', ')}`}
        >
          {categories.map((c, i) => {
            const y = i * (BAR + GAP)
            const w = max ? Math.max(2, (c.total / max) * track) : 0
            return (
              <g key={c.category}>
                <text className="axis bar-label" x={LABEL_W - 10} y={y + BAR / 2} dy="0.32em" textAnchor="end">
                  {c.category}
                </text>
                {/* Rounded data-end; the small square rect keeps the baseline end square. */}
                <rect
                  className="bar"
                  data-testid="category-bar"
                  data-category={c.category}
                  x={LABEL_W}
                  y={y}
                  width={w}
                  height={BAR}
                  rx="4"
                >
                  <title>{`${c.category}: ${usd(c.total)} across ${c.count} expense${c.count === 1 ? '' : 's'}`}</title>
                </rect>
                <rect className="bar" x={LABEL_W} y={y} width={Math.min(4, w)} height={BAR} aria-hidden="true" />
                <text className="bar-value" x={LABEL_W + w + 8} y={y + BAR / 2} dy="0.32em">
                  {usd(c.total)}
                </text>
              </g>
            )
          })}
        </svg>
      </div>
      <details>
        <summary>Show data table</summary>
        <table>
          <thead>
            <tr>
              <th scope="col">Category</th>
              <th scope="col">Expenses</th>
              <th scope="col">Total</th>
            </tr>
          </thead>
          <tbody>
            {categories.map((c) => (
              <tr key={c.category}>
                <td>{c.category}</td>
                <td>{c.count}</td>
                <td>{usd(c.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  )
}
