import { render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ExpenseForm from '../components/ExpenseForm'

describe('expense form default date', () => {
  const originalTz = process.env.TZ
  beforeEach(() => {
    // 12:00 UTC on 3 December is already 02:00 on 4 December in Kiritimati (UTC+14).
    process.env.TZ = 'Pacific/Kiritimati'
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-12-03T12:00:00Z'))
  })
  afterEach(() => {
    vi.useRealTimers()
    process.env.TZ = originalTz
  })

  it("defaults to the user's local date, not the UTC date", () => {
    render(<ExpenseForm onSubmit={() => {}} />)
    expect(screen.getByLabelText(/date/i)).toHaveValue('2026-12-04')
  })
})
