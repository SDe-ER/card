import { describe, expect, it } from 'vitest'

import docEditorSource from '../pages/DocEditor.vue?raw'
import equipmentSource from '../pages/Equipment.vue?raw'
import fieldInputSource from '../components/FieldInput.vue?raw'
import routerSource from '../router.ts?raw'
import unitActionsSource from '../components/UnitActions.vue?raw'
import {
  daysTo,
  fromLocalInput,
  toLocalInput,
  todayLocal,
  expiryAlerts,
  fieldOf,
  newValues,
  savePayload,
  type DocForm,
  type FieldMeta,
} from './docs'

const field = (
  fieldname: string,
  fieldtype: string,
  extra: Partial<FieldMeta> = {},
): FieldMeta => ({
  fieldname,
  label: fieldname,
  fieldtype,
  reqd: 0,
  read_only: 0,
  permlevel: 0,
  write: true,
  ...extra,
})

const form: DocForm = {
  doctype: 'Card Equipment',
  create: true,
  write: true,
  delete: false,
  print: true,
  read_levels: [0, 1],
  write_levels: [0],
  title_field: 'equipment_name',
  default_company: 'Only Co',
  defaults: { status: 'Active', is_unit: 0, registration_expiry: '2026-12-02' },
  filters: ['status'],
  sections: [
    {
      label: 'Main',
      fields: [
        field('equipment_name', 'Data'),
        field('company', 'Link', { permlevel: 1, write: false, options: 'Company' }),
        field('status', 'Select', { options: ['', 'Active', 'Stopped'] }),
        field('daily_hours', 'Float'),
        field('registration_expiry', 'Date'),
        field('insurance_expiry', 'Date'),
        field('rate', 'Currency', { permlevel: 1, write: false }),
        field('is_unit', 'Check'),
        field('components', 'Table', {
          permlevel: 1,
          write: false,
          columns: [field('component', 'Link', { write: false })],
        }),
      ],
    },
  ],
}

describe('equipment data helpers (phase b)', () => {
  it('a new record starts with the DocType defaults and the only company the user may use', () => {
    expect(newValues(form)).toMatchObject({
      status: 'Active',
      is_unit: 0,
      registration_expiry: '2026-12-02',
      company: 'Only Co',
      components: [],
    })
    expect(newValues(form, { equipment: 'CEQ-1' })).toMatchObject({ equipment: 'CEQ-1' })
    expect(newValues({ ...form, default_company: null }).company).toBeUndefined()
  })

  it('a save sends only the fields the user may type, numbers as numbers and empty as empty', () => {
    const payload = savePayload(
      form,
      {
        equipment_name: 'Loader',
        company: 'Forged Co',
        rate: 999,
        daily_hours: '8.5',
        status: '',
        is_unit: true,
        components: [{ name: 'r1', component: 'X' }],
      },
      { name: 'CEQ-1', modified: 'M' },
    )
    expect(payload.values).toEqual({
      equipment_name: 'Loader',
      status: null,
      daily_hours: 8.5,
      registration_expiry: null,
      insurance_expiry: null,
      is_unit: 1,
    })
    expect(payload.values).not.toHaveProperty('company')
    expect(payload.values).not.toHaveProperty('rate')
    // a table the user cannot write is not sent
    expect(payload.tables).toEqual({})
    expect(payload).toMatchObject({ name: 'CEQ-1', modified: 'M' })
  })

  it('a table the user may write is sent by rows, with the names of the stored ones', () => {
    const writable: DocForm = {
      ...form,
      sections: [
        {
          label: 'Main',
          fields: [
            field('components', 'Table', {
              write: true,
              columns: [
                field('component', 'Link'),
                field('role', 'Data'),
                field('to_date', 'Date', { write: false }),
              ],
            }),
          ],
        },
      ],
    }
    const payload = savePayload(
      writable,
      {
        components: [
          { name: 'r1', component: 'A', role: '', to_date: '2026-01-01' },
          { component: 'B' },
        ],
      },
      {},
    )
    expect(payload.tables.components).toEqual([
      { name: 'r1', component: 'A', role: null },
      { component: 'B', role: null },
    ])
  })

  it('the days to an expiry date, and the alerts of the expiries within 30 days', () => {
    const today = new Date(2026, 11, 1)
    expect(daysTo('2026-12-31', today)).toBe(30)
    expect(daysTo('2026-11-30', today)).toBe(-1)
    expect(daysTo(null, today)).toBeNull()
    const alerts = expiryAlerts(
      { registration_expiry: '2026-11-20', insurance_expiry: '2027-06-01' },
      form,
      today,
    )
    expect(alerts).toEqual([{ field: 'registration_expiry', days: -11 }])
  })

  it('a field the server did not describe is not found', () => {
    expect(fieldOf(form, 'rate')?.permlevel).toBe(1)
    expect(fieldOf(form, 'internal_hourly_rate')).toBeUndefined()
  })
})

describe('what the screens draw', () => {
  it('a field is an input only when the user may type into it; a read-only value otherwise', () => {
    expect(fieldInputSource).toContain('props.editable && props.field.write')
  })

  it('a column the server did not send is not drawn on the list', () => {
    expect(equipmentSource).toContain("has('ownership')")
    expect(equipmentSource).toContain("has('company')")
  })

  it('the record page is driven by the DocType meta, not by a field list of its own', () => {
    expect(docEditorSource).toContain('getDocForm(doctype)')
    expect(docEditorSource).toContain('<DocFormFields')
  })

  it('the equipment routes are wide, need no Employee and are admitted by the server flag', () => {
    expect(routerSource).toContain('meta: { equipment: true, wide: true')
    expect(routerSource).toContain('to.meta.equipment && ctx?.equipment')
  })
})

describe('review fixes (PR #397)', () => {
  it('today is the local calendar day, not the UTC one', () => {
    // 00:30 local on 1 December: toISOString would say 30 November in a UTC+3 zone
    expect(todayLocal(new Date(2026, 11, 1, 0, 30))).toBe('2026-12-01')
    expect(todayLocal(new Date(2026, 0, 9, 23, 59))).toBe('2026-01-09')
    expect(unitActionsSource).toContain('todayLocal()')
    expect(unitActionsSource).not.toContain('toISOString')
  })

  it('a Datetime goes between Frappe and the datetime-local input', () => {
    expect(toLocalInput('2026-12-01 10:30:00')).toBe('2026-12-01T10:30')
    expect(toLocalInput(null)).toBe('')
    expect(fromLocalInput('2026-12-01T10:30')).toBe('2026-12-01 10:30:00')
    expect(fromLocalInput('')).toBeNull()
  })

  it('a record saved as new is an existing record from then on', () => {
    expect(docEditorSource).toContain('const isNew = ref(')
    expect(docEditorSource).toContain('isNew.value = false')
  })

  it('a deleted assignment goes back to its machine', () => {
    expect(docEditorSource).toContain("name: 'EquipmentView', params: { name: machine }")
  })
})
