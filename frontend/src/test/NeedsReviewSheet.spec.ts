import { beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, ref } from 'vue'
import { byAttr, click, flush, mount, textOf } from './renderer'

// Issue #368: the action sheet of a request, mounted with its real logic. Every line starts accepted; a rejection
// needs a note before anything is sent; the server's refusal is shown as it is, with the Desk link of the review.

vi.mock('frappe-ui', async () => {
  const { defineComponent, h } = await import('vue')
  const Button = defineComponent({
    props: ['label', 'loading', 'variant', 'theme', 'size', 'iconLeft', 'disabled'],
    setup:
      (props, { attrs }) =>
      () =>
        h('button', { ...attrs, disabled: props.disabled }, props.label),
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

vi.mock('../data/needsReview', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/needsReview')>()),
  reviewRequest: vi.fn(),
  approveReview: vi.fn(),
}))

import { ApiError } from '../data/api'
import * as needs from '../data/needsReview'
import type { RequestToReview } from '../data/needsReview'
import { __ } from '../i18n'
import NeedsReviewSheet from '../components/NeedsReviewSheet.vue'

const m = vi.mocked(needs)

const line = (name: string, qty: number) => ({
  name,
  kind: 'Part' as const,
  item_code: `ITEM-${name}`,
  description: null,
  qty,
  uom: null,
  reason: null,
  fit_status: null,
  fit_reason: null,
  repeat_flag: 0,
})

const REQUEST: RequestToReview = {
  name: 'ENR-1',
  equipment: 'CEQ-1',
  equipment_name: 'Loader',
  operator: 'HR-EMP-1',
  operator_name: 'Operator One',
  project: 'P1',
  request_date: '2026-12-01',
  review_status: 'Pending',
  notes: null,
  items: [line('l1', 4), line('l2', 2)],
  review: null,
  review_submitted: false,
  actions: ['review'],
}

function open(mode: 'review' | 'approve', request = REQUEST) {
  const done = vi.fn()
  const shown = ref(true)
  const host = defineComponent({
    setup: () => () =>
      h(NeedsReviewSheet, {
        open: shown.value,
        'onUpdate:open': (v: boolean) => (shown.value = v),
        request,
        mode,
        onDone: done,
      }),
  })
  return { done, shown, view: mount(host, (app) => (app.config.globalProperties.__ = __)) }
}

const type = async (root: Parameters<typeof byAttr>[0], text: string) => {
  const input = byAttr(root, 'data-testid', 'note-input')[0]
  ;(input.props.onInput as (e: unknown) => void)({ target: { value: text } })
  await flush()
}

beforeEach(() => vi.resetAllMocks())

describe('NeedsReviewSheet review mode', () => {
  it('starts with every line ticked and accepts them all with the note', async () => {
    m.reviewRequest.mockResolvedValue({ review: 'ENV-1', accepted: 2, rejected: 0 })
    const { done, shown, view } = open('review')
    const { root } = await view
    expect(byAttr(root, 'data-line').map((n) => n.props.checked)).toEqual([true, true])
    await type(root, '  ok ')
    await click(byAttr(root, 'data-action', 'accept')[0])
    expect(m.reviewRequest).toHaveBeenCalledWith('ENR-1', 'approve', '  ok ', [])
    expect(done).toHaveBeenCalledOnce()
    expect(shown.value).toBe(false)
  })

  it('sends the unticked line as rejected', async () => {
    m.reviewRequest.mockResolvedValue({ review: 'ENV-1', accepted: 1, rejected: 1 })
    const { view } = open('review')
    const { root } = await view
    const box = byAttr(root, 'data-line', 'l2')[0]
    ;(box.props.onChange as () => void)()
    await flush()
    await click(byAttr(root, 'data-action', 'accept')[0])
    expect(m.reviewRequest).toHaveBeenCalledWith('ENR-1', 'approve', '', ['l2'])
  })

  it('refuses a rejection without a note before calling the server, then rejects with it', async () => {
    m.reviewRequest.mockResolvedValue({ review: 'ENV-1', accepted: 0, rejected: 2 })
    const { done, view } = open('review')
    const { root } = await view
    await click(byAttr(root, 'data-action', 'reject')[0])
    expect(m.reviewRequest).not.toHaveBeenCalled()
    expect(textOf(root)).toContain('Enter the reason for rejecting the request.')
    await type(root, 'Duplicate request')
    await click(byAttr(root, 'data-action', 'reject')[0])
    expect(m.reviewRequest).toHaveBeenCalledWith('ENR-1', 'reject', 'Duplicate request', [
      'l1',
      'l2',
    ])
    expect(done).toHaveBeenCalledOnce()
  })

  it('shows the server refusal as it is and keeps the sheet open', async () => {
    m.reviewRequest.mockRejectedValue(new ApiError('This request is not waiting for review.', 417))
    const { done, shown, view } = open('review')
    const { root } = await view
    await click(byAttr(root, 'data-action', 'accept')[0])
    expect(textOf(root)).toContain('This request is not waiting for review.')
    expect(done).not.toHaveBeenCalled()
    expect(shown.value).toBe(true)
  })
})

describe('NeedsReviewSheet approve mode', () => {
  const held = {
    ...REQUEST,
    review_status: 'In review',
    review: {
      name: 'ENV-7',
      approved: false,
      shared: false,
      lines: [
        {
          request: 'ENR-1',
          description: null,
          item_code: 'ITEM-l1',
          requested_qty: 4,
          approved_qty: 3,
          route: 'Buy for project',
          warehouse: null,
        },
      ],
    },
  }

  it('approves the review that holds the request', async () => {
    m.approveReview.mockResolvedValue({ review: 'ENV-7', material_requests: [] })
    const { done, view } = open('approve', held)
    const { root } = await view
    expect(byAttr(root, 'data-line')).toEqual([])
    expect(textOf(root)).toContain('3 / 4')
    expect(textOf(root)).toContain('Buy for project')
    await click(byAttr(root, 'data-action', 'approve')[0])
    expect(m.approveReview).toHaveBeenCalledWith('ENV-7')
    expect(done).toHaveBeenCalledOnce()
  })

  it('shows the refusal and the Desk link of the review', async () => {
    m.approveReview.mockRejectedValue(
      new ApiError('Match these lines to an Item before approval: lamp', 417),
    )
    const { view } = open('approve', held)
    const { root } = await view
    await click(byAttr(root, 'data-action', 'approve')[0])
    expect(textOf(root)).toContain('Match these lines to an Item before approval')
    expect(byAttr(root, 'data-testid', 'desk-link')[0].props.href).toBe(
      '/app/equipment-needs-review/ENV-7',
    )
  })
})
