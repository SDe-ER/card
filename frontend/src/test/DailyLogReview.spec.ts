import { beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, reactive } from 'vue'
import { byAttr, click, flush, mount, textOf, type TestNode } from './renderer'

// Issue #359: the review buttons of a daily log, mounted with their real logic. The server's answer
// decides which buttons exist; a return needs a reason; a refusal is shown as the server's text.

vi.mock('frappe-ui', async () => {
  const { defineComponent, h } = await import('vue')
  const Button = defineComponent({
    props: ['label', 'loading', 'variant', 'theme', 'size', 'iconLeft', 'type'],
    setup:
      (props, { attrs }) =>
      () =>
        h('button', { ...attrs }, props.label),
  })
  const ErrorMessage = defineComponent({
    props: ['message'],
    setup:
      (props, { attrs }) =>
      () =>
        props.message ? h('div', { ...attrs, role: 'alert' }, props.message) : null,
  })
  const FormControl = defineComponent({
    props: ['modelValue', 'label'],
    emits: ['update:modelValue'],
    setup:
      (props, { attrs, emit }) =>
      () =>
        h('textarea', {
          ...attrs,
          value: props.modelValue,
          onInput: (e: { target: { value: string } }) => emit('update:modelValue', e.target.value),
        }),
  })
  const BottomSheet = defineComponent({
    props: ['open', 'title'],
    setup:
      (props, { slots }) =>
      () =>
        props.open ? h('div', { 'data-sheet': '' }, slots.default?.()) : null,
  })
  return { BottomSheet, Button, ErrorMessage, FormControl }
})

vi.mock('../data/dailyLogReview', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/dailyLogReview')>()),
  reviewActions: vi.fn(),
  reviewLog: vi.fn(),
}))

import { ApiError } from '../data/api'
import type { DailyLog } from '../data/dailyLog'
import * as review from '../data/dailyLogReview'
import { __ } from '../i18n'
import DailyLogReview from '../components/DailyLogReview.vue'
import reviewSource from '../components/DailyLogReview.vue?raw'

const m = vi.mocked(review)

const LOG = {
  name: 'CDL-1',
  company: 'C',
  project: 'P',
  log_date: '2026-11-09',
  docstatus: 1,
  approval_status: 'Pending',
  modified: '2026-11-09 10:00:00',
  rows: [],
} as DailyLog

function open(roles: string[], log = LOG) {
  const reloaded = vi.fn()
  const host = defineComponent({
    setup: () => () => h(DailyLogReview, { log, roles, onReload: reloaded }),
  })
  return { reloaded, view: mount(host, (app) => (app.config.globalProperties.__ = __)) }
}

const actions = (root: TestNode) => byAttr(root, 'data-action').map((n) => n.props['data-action'])

beforeEach(() => vi.resetAllMocks())

describe('DailyLogReview', () => {
  it('asks again when the log changes, so no stale button stays', async () => {
    m.reviewActions.mockResolvedValueOnce(['approve', 'return']).mockResolvedValueOnce([])
    const state = reactive({ log: LOG })
    const host = defineComponent({
      setup: () => () => h(DailyLogReview, { log: state.log, roles: ['Card Manager'] }),
    })
    const { root } = await mount(host, (app) => (app.config.globalProperties.__ = __))
    expect(actions(root)).toEqual(['approve', 'return'])
    state.log = { ...LOG, approval_status: 'Approved', modified: '2026-11-09 11:00:00' }
    await flush()
    expect(m.reviewActions).toHaveBeenCalledTimes(2)
    expect(actions(root)).toEqual([])
  })

  it('uses the blue accent of the other primary buttons', () => {
    expect(reviewSource.match(/theme="blue"/g)?.length).toBe(2)
  })

  it('shows exactly the buttons the server offers', async () => {
    m.reviewActions.mockResolvedValue(['approve', 'return'])
    const { root } = await open(['Card Manager']).view
    expect(actions(root)).toEqual(['approve', 'return'])
    expect(m.reviewActions).toHaveBeenCalledWith('CDL-1')
  })

  it('shows nothing, and asks nothing, for an operator', async () => {
    const { root } = await open(['Card Operator']).view
    expect(actions(root)).toEqual([])
    expect(m.reviewActions).not.toHaveBeenCalled()
  })

  it('shows nothing when the server offers nothing or cannot be reached', async () => {
    m.reviewActions.mockResolvedValue([])
    expect(actions((await open(['Card Supervisor']).view).root)).toEqual([])
    m.reviewActions.mockRejectedValue(new Error('offline'))
    expect(actions((await open(['Card Supervisor']).view).root)).toEqual([])
  })

  it('approves with one tap and reloads the log', async () => {
    m.reviewActions.mockResolvedValue(['approve', 'return'])
    m.reviewLog.mockResolvedValue({} as DailyLog)
    const { reloaded, view } = open(['Card Manager'])
    const { root } = await view
    await click(byAttr(root, 'data-action', 'approve')[0])
    expect(m.reviewLog).toHaveBeenCalledWith(LOG, 'approve', '')
    expect(reloaded).toHaveBeenCalledOnce()
  })

  it('refuses an empty reason before calling the server, then returns with the reason', async () => {
    m.reviewActions.mockResolvedValue(['approve', 'return'])
    m.reviewLog.mockResolvedValue({} as DailyLog)
    const { reloaded, view } = open(['Card Manager'])
    const { root } = await view
    await click(byAttr(root, 'data-action', 'return')[0])
    const form = byAttr(root, 'data-testid', 'return-sheet')[0]
    const submit = () => (form.props.onSubmit as (e: unknown) => unknown)({ preventDefault() {} })
    await submit()
    await flush()
    expect(m.reviewLog).not.toHaveBeenCalled()
    expect(textOf(root)).toContain('Enter the reason for returning the daily log.')
    const input = byAttr(root, 'data-testid', 'return-reason-input')[0]
    ;(input.props.onInput as (e: unknown) => void)({ target: { value: 'Day hours too high' } })
    await flush()
    await submit()
    await flush()
    expect(m.reviewLog).toHaveBeenCalledWith(LOG, 'return', 'Day hours too high')
    expect(reloaded).toHaveBeenCalledOnce()
  })

  it('shows the server refusal as it is, without reloading', async () => {
    m.reviewActions.mockResolvedValue(['approve'])
    m.reviewLog.mockRejectedValue(
      new ApiError('Only Card Manager may approve or return a daily log.', 403),
    )
    const { reloaded, view } = open(['Card Manager'])
    const { root } = await view
    await click(byAttr(root, 'data-action', 'approve')[0])
    expect(textOf(root)).toContain('Only Card Manager may approve or return a daily log.')
    expect(reloaded).not.toHaveBeenCalled()
  })

  it('asks to reload after a stale save', async () => {
    m.reviewActions.mockResolvedValue(['approve'])
    m.reviewLog.mockRejectedValue(new ApiError('changed', 409, 'TimestampMismatchError'))
    const { reloaded, view } = open(['Card Manager'])
    const { root } = await view
    await click(byAttr(root, 'data-action', 'approve')[0])
    expect(textOf(root)).toContain('This daily log was changed meanwhile.')
    expect(reloaded).toHaveBeenCalledOnce()
  })
})
