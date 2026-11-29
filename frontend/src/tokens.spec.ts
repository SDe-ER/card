import { describe, expect, it } from 'vitest'

// Reads src/tokens.css, the one definition of the colours, and checks WCAG AA (4.5:1) for every
// text and surface pair the screens use.
const css = Object.values(
  import.meta.glob('./tokens.css', { query: '?raw', import: 'default', eager: true }),
)[0] as string
const lightBlock = css.slice(0, css.indexOf(':root[dir'))

function token(name: string): string {
  const m = lightBlock.match(new RegExp(`--${name}: *(#[0-9a-f]{6})`, 'i'))
  if (!m) throw new Error(`no token ${name}`)
  return m[1]
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
  const lin = (v: number) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
  return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
}

function ratio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

const surfaces = ['card-canvas', 'card-surface', 'card-section']
const textOnSurface = [
  'card-ink',
  'card-ink-soft',
  'card-muted',
  'card-accent-strong',
  'status-off-fg',
]

describe('design tokens, WCAG AA', () => {
  it.each(textOnSurface.flatMap((fg) => surfaces.map((bg) => [fg, bg])))(
    '%s on %s is at least 4.5:1',
    (fg, bg) => {
      expect(ratio(token(fg), token(bg))).toBeGreaterThanOrEqual(4.5)
    },
  )

  it.each(['ok', 'warn', 'bad', 'off', 'info'])(
    'status %s text on its tint is at least 4.5:1',
    (tone) => {
      expect(ratio(token(`status-${tone}-fg`), token(`status-${tone}-bg`))).toBeGreaterThanOrEqual(
        4.5,
      )
    },
  )

  it('white text on the accent button fill is at least 4.5:1', () => {
    expect(ratio(token('card-on-accent'), token('card-accent-strong'))).toBeGreaterThanOrEqual(4.5)
  })

  it.each(['card-surface', 'card-canvas'])(
    'subtle placeholder colour on %s is at least 3:1',
    (bg) => {
      expect(ratio(token('card-subtle'), token(bg))).toBeGreaterThanOrEqual(3)
    },
  )

  it('has a reduced-motion rule that zeroes the durations', () => {
    expect(css).toMatch(/prefers-reduced-motion: reduce[\s\S]*--motion-base: 0ms/)
  })
})
