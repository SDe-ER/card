import { describe, expect, it } from 'vitest'

import fleetSource from '../pages/ManagementFleet.vue?raw'
import { latestOnly } from './management'

// Issue #358 review: the fleet filter must show the answer of the latest request only.
function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (error: Error) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

function setup(loads: Promise<string[]>[]) {
  const state = { rows: null as string[] | null, error: '' }
  let call = 0
  const run = latestOnly((_: string) => loads[call++], {
    start: () => {
      state.rows = null
      state.error = ''
    },
    ok: (r) => (state.rows = r),
    fail: (m) => (state.error = m),
  })
  return { state, run }
}

describe('latestOnly', () => {
  it('two overlapping loads: the older answer arriving last does not overwrite the latest rows', async () => {
    const first = deferred<string[]>()
    const second = deferred<string[]>()
    const { state, run } = setup([first.promise, second.promise])
    const a = run('A')
    const b = run('B')
    second.resolve(['latest'])
    await b
    first.resolve(['stale'])
    await a
    expect(state.rows).toEqual(['latest'])
  })

  it('a stale failure does not show an error over the latest rows', async () => {
    const first = deferred<string[]>()
    const second = deferred<string[]>()
    const { state, run } = setup([first.promise, second.promise])
    const a = run('A')
    const b = run('B')
    second.resolve(['latest'])
    await b
    first.reject(new Error('old failure'))
    await a
    expect(state.error).toBe('')
    expect(state.rows).toEqual(['latest'])
  })

  it('a failed load followed by a successful one shows no error', async () => {
    const first = deferred<string[]>()
    const second = deferred<string[]>()
    const { state, run } = setup([first.promise, second.promise])
    const a = run('A')
    first.reject(new Error('boom'))
    await a
    expect(state.error).toBe('boom')
    const b = run('B')
    expect(state.error).toBe('')
    second.resolve(['ok'])
    await b
    expect(state.error).toBe('')
    expect(state.rows).toEqual(['ok'])
  })

  it('the fleet page loads through latestOnly', () => {
    expect(fleetSource).toContain('latestOnly')
  })
})
