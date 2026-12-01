import { describe, expect, it } from 'vitest'

import editorSource from '../pages/TransportEditor.vue?raw'
import listSource from '../pages/Transports.vue?raw'
import routerSource from '../router.ts?raw'
import { needs, printUrl, stateOf } from './transport'

describe('transport helpers', () => {
  it('names the three document states', () => {
    expect([0, 1, 2].map(stateOf)).toEqual(['Draft', 'Submitted', 'Cancelled'])
  })

  it('draws the inputs each financial decision needs', () => {
    expect(needs('Bill customer')).toEqual({ billing: true, absorption: false, recovery: false })
    expect(needs('Company absorbs').absorption).toBe(true)
    expect(needs('Recover from equipment supplier').recovery).toBe(true)
    expect(needs('Return for correction')).toEqual({
      billing: false,
      absorption: false,
      recovery: false,
    })
  })

  it('prints with the standard endpoint and the transport print format', () => {
    const url = printUrl('TRN-0001')
    expect(url).toContain('/api/method/frappe.utils.print_format.download_pdf')
    expect(url).toContain('name=TRN-0001')
    expect(url).toContain('format=Equipment+Transport+Print')
  })
})

describe('transport screens', () => {
  it('are routed behind the transports session flag', () => {
    for (const name of ['Transports', 'TransportNew', 'TransportView']) {
      expect(routerSource).toContain(`name: '${name}'`)
    }
    expect(routerSource).toContain('to.meta.transports && ctx?.transports')
  })

  it('draw every transition button from the server answer, never from a role name', () => {
    for (const flag of [
      'actions?.submit',
      'actions?.cancel',
      'actions?.amend',
      'actions?.delete',
    ]) {
      expect(editorSource).toContain(flag)
    }
    expect(editorSource).not.toMatch(/.roles|hasRole|isReviewer/)
  })

  it('draw the amount column only when the server sent it', () => {
    expect(listSource).toContain("has('amount')")
  })
})
