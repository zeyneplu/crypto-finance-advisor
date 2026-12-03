import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import PriceChart from '../components/PriceChart'
import history from './fixtures/history_btc.json'

const points = history.points
const first = points[0]
const last = points[points.length - 1]
const usd = (n) => '$' + n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

describe('PriceChart', () => {
  it('draws one line and describes it for screen readers', () => {
    render(<PriceChart points={points} symbol="BTC" />)
    const chart = screen.getByRole('img', { name: /BTC price/i })
    expect(chart.getAttribute('aria-label')).toContain(first.date)
    expect(chart.getAttribute('aria-label')).toContain(last.date)
    expect(chart.querySelectorAll('path[data-series="price"]')).toHaveLength(1)
  })

  it('labels the latest price at the end of the line', () => {
    render(<PriceChart points={points} symbol="BTC" />)
    expect(screen.getByTestId('end-label')).toHaveTextContent(usd(last.price))
  })

  it('offers every value in a table view', () => {
    render(<PriceChart points={points} symbol="BTC" />)
    const table = screen.getByRole('table', { hidden: true })
    expect(within(table).getAllByRole('row', { hidden: true })).toHaveLength(points.length + 1)
  })

  it('reads values with the keyboard: focus shows the latest day, arrows step back', () => {
    render(<PriceChart points={points} symbol="BTC" />)
    const chart = screen.getByRole('img', { name: /BTC price/i })
    fireEvent.focus(chart)
    expect(screen.getByRole('tooltip')).toHaveTextContent(last.date)
    fireEvent.keyDown(chart, { key: 'ArrowLeft' })
    const prev = points[points.length - 2]
    expect(screen.getByRole('tooltip')).toHaveTextContent(prev.date)
    expect(screen.getByRole('tooltip')).toHaveTextContent(usd(prev.price))
  })

  it('says so when there is no data', () => {
    render(<PriceChart points={[]} symbol="BTC" />)
    expect(screen.getByText(/no price data/i)).toBeInTheDocument()
  })
})
