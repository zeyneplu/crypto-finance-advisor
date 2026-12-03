import { useEffect, useMemo, useRef, useState } from 'react'
import { tick, usd } from '../format'

// Single-series line chart in plain SVG (no chart library):
// 2px line, 10% area wash, end dot with a surface ring and a direct end label,
// hairline grid, crosshair + tooltip on hover and keyboard, and a table view.
// Drawn at the container's real width (not scaled), so text stays legible on
// a phone. 640 is the fallback where layout cannot be measured (tests, SSR).
const DEFAULT_W = 640
const H = 240
const PAD = { top: 16, right: 92, bottom: 28, left: 60 }

function useWidth(ref) {
  const [width, setWidth] = useState(DEFAULT_W)
  useEffect(() => {
    const el = ref.current
    if (!el || typeof ResizeObserver === 'undefined') return undefined
    const observer = new ResizeObserver(([entry]) => {
      const w = Math.round(entry.contentRect.width)
      if (w > 0) setWidth(Math.max(300, w))
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [ref])
  return width
}

function niceTicks(min, max, count = 4) {
  const span = max - min || Math.abs(max) || 1
  const raw = span / count
  const mag = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw)
  const lo = Math.floor(min / step) * step
  const hi = Math.ceil(max / step) * step
  const ticks = []
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(Number(v.toFixed(10)))
  return ticks
}

export default function PriceChart({ points, symbol }) {
  const [active, setActive] = useState(null)
  const frame = useRef(null)
  const W = useWidth(frame)

  const geo = useMemo(() => {
    if (!points.length) return null
    const prices = points.map((p) => p.price)
    const ticks = niceTicks(Math.min(...prices), Math.max(...prices))
    const yMin = ticks[0]
    const yMax = ticks[ticks.length - 1]
    const innerW = W - PAD.left - PAD.right
    const innerH = H - PAD.top - PAD.bottom
    const x = (i) => PAD.left + (points.length === 1 ? innerW / 2 : (i / (points.length - 1)) * innerW)
    const y = (v) => PAD.top + innerH - ((v - yMin) / (yMax - yMin || 1)) * innerH
    const line = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.price).toFixed(1)}`).join('')
    const base = PAD.top + innerH
    const area = `${line}L${x(points.length - 1).toFixed(1)},${base}L${x(0).toFixed(1)},${base}Z`
    return { ticks, x, y, line, area, base, innerW }
  }, [points, W])

  if (!geo) return <p className="muted">No price data to show.</p>

  const first = points[0]
  const last = points[points.length - 1]
  const prices = points.map((p) => p.price)
  const label =
    `${symbol} price in US dollars, daily, ${first.date} to ${last.date}: ` +
    `from ${usd(first.price)} to ${usd(last.price)}, low ${usd(Math.min(...prices))}, high ${usd(Math.max(...prices))}.`
  const lastX = geo.x(points.length - 1)
  const lastY = geo.y(last.price)
  const shown = active === null ? null : points[active]
  const midIndex = Math.floor((points.length - 1) / 2)
  const dateTicks = W < 480 ? [0, points.length - 1] : [0, midIndex, points.length - 1]

  function nearest(clientX, rect) {
    const svgX = ((clientX - rect.left) / rect.width) * W
    const t = (svgX - PAD.left) / geo.innerW
    return Math.max(0, Math.min(points.length - 1, Math.round(t * (points.length - 1))))
  }

  function onKeyDown(e) {
    const steps = { ArrowLeft: -1, ArrowRight: 1, Home: -Infinity, End: Infinity }
    if (!(e.key in steps)) return
    e.preventDefault()
    const from = active ?? points.length - 1
    const to = Math.max(0, Math.min(points.length - 1, from + steps[e.key]))
    setActive(Number.isFinite(to) ? to : steps[e.key] < 0 ? 0 : points.length - 1)
  }

  return (
    <figure className="chart">
      <div className="chart-frame" ref={frame}>
        <svg
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label={label}
          tabIndex={0}
          onFocus={() => setActive(points.length - 1)}
          onBlur={() => setActive(null)}
          onKeyDown={onKeyDown}
          onPointerMove={(e) => setActive(nearest(e.clientX, e.currentTarget.getBoundingClientRect()))}
          onPointerLeave={() => setActive(null)}
        >
          {geo.ticks.map((t) => (
            <g key={t}>
              <line className="grid" x1={PAD.left} x2={W - PAD.right} y1={geo.y(t)} y2={geo.y(t)} />
              <text className="axis" x={PAD.left - 8} y={geo.y(t)} dy="0.32em" textAnchor="end">
                {tick(t)}
              </text>
            </g>
          ))}
          <line className="baseline" x1={PAD.left} x2={W - PAD.right} y1={geo.base} y2={geo.base} />
          {dateTicks.map((i) => (
            <text
              key={i}
              className="axis"
              x={geo.x(i)}
              y={H - 8}
              textAnchor={i === 0 ? 'start' : i === points.length - 1 ? 'end' : 'middle'}
            >
              {points[i].date}
            </text>
          ))}
          <path className="area" d={geo.area} />
          <path className="line" data-series="price" d={geo.line} />
          <circle className="dot" cx={lastX} cy={lastY} r="4" />
          <text className="end-label" data-testid="end-label" x={lastX + 10} y={lastY} dy="0.32em">
            {usd(last.price)}
          </text>
          {shown && (
            <g className="crosshair">
              <line x1={geo.x(active)} x2={geo.x(active)} y1={PAD.top} y2={geo.base} />
              <circle className="dot" cx={geo.x(active)} cy={geo.y(shown.price)} r="4" />
            </g>
          )}
        </svg>
        {shown && (
          <div
            className="tooltip"
            role="tooltip"
            style={{
              left: `${(geo.x(active) / W) * 100}%`,
              transform: geo.x(active) > W / 2 ? 'translateX(calc(-100% - 12px))' : 'translateX(12px)',
            }}
          >
            <strong>{usd(shown.price)}</strong>
            <span>{shown.date}</span>
          </div>
        )}
      </div>
      <figcaption className="muted">
        Daily price, last {points.length} days. Hover, or focus the chart and use the arrow keys, to
        read values.
      </figcaption>
      <details>
        <summary>Show data table</summary>
        <table>
          <thead>
            <tr>
              <th scope="col">Date</th>
              <th scope="col">Price (USD)</th>
            </tr>
          </thead>
          <tbody>
            {points.map((p) => (
              <tr key={p.date}>
                <td>{p.date}</td>
                <td>{usd(p.price)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  )
}
