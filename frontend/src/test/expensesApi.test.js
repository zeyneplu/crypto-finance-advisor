import { describe, expect, it } from 'vitest'
import { createExpense, deleteExpense, getSummary, importCsv, listExpenses } from '../api'
import created from './fixtures/created.json'
import createErrors from './fixtures/create_errors.json'
import importOk from './fixtures/import_ok.json'
import importRowErrors from './fixtures/import_row_errors.json'
import list4 from './fixtures/expenses_after_delete.json'
import summary from './fixtures/summary.json'
import { installFetch } from './fakeApi'

describe('expenses api client', () => {
  it('lists expenses and reads the summary', async () => {
    installFetch({ '/api/expenses': list4, '/api/expenses/summary': summary })
    expect((await listExpenses()).expenses).toHaveLength(4)
    expect((await getSummary()).total).toBe(524.16)
  })

  it('posts a new expense as JSON', async () => {
    const fetchMock = installFetch({ 'POST /api/expenses': { status: 201, body: created } })
    const body = await createExpense({ description: 'Coffee with friends', amount: 4.5, date: '2026-11-07' })
    expect(body.id).toBe(created.id)
    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/expenses')
    expect(options.method).toBe('POST')
    expect(options.headers['Content-Type']).toBe('application/json')
    expect(JSON.parse(options.body)).toEqual({ description: 'Coffee with friends', amount: 4.5, date: '2026-11-07' })
  })

  it('exposes per-field errors from a 400', async () => {
    installFetch({ 'POST /api/expenses': { status: 400, body: createErrors } })
    const err = await createExpense({ description: '', amount: -1 }).catch((e) => e)
    expect(err.fields).toEqual(createErrors.errors)
  })

  it('deletes by id and accepts an empty 204', async () => {
    const fetchMock = installFetch({ 'DELETE /api/expenses/5': { status: 204, body: undefined } })
    await expect(deleteExpense(5)).resolves.toBeUndefined()
    expect(fetchMock.mock.calls[0][1].method).toBe('DELETE')
  })

  it('uploads a CSV as the "file" form field', async () => {
    const fetchMock = installFetch({ 'POST /api/expenses/import': { status: 201, body: importOk } })
    const file = new File(['date,description,amount\n'], 'statement.csv', { type: 'text/csv' })
    expect(await importCsv(file)).toEqual(importOk)
    const form = fetchMock.mock.calls[0][1].body
    expect(form).toBeInstanceOf(FormData)
    expect(form.get('file').name).toBe('statement.csv')
  })

  it('exposes row errors from a rejected import', async () => {
    installFetch({ 'POST /api/expenses/import': { status: 400, body: importRowErrors } })
    const err = await importCsv(new File(['x'], 'bad.csv')).catch((e) => e)
    expect(err.message).toMatch(/no rows were imported/)
    expect(err.rows).toEqual(importRowErrors.row_errors)
  })
})
