import { afterEach, describe, expect, it, vi } from 'vitest'
import { createSSRApp, h } from 'vue'
import { renderToString } from 'vue/server-renderer'
import StateView from './StateView.vue'
import StateViewSource from './StateView.vue?raw'
import BellSource from './NotificationBell.vue?raw'
import NotificationsSource from '../pages/Notifications.vue?raw'
import { __ } from '../i18n'
import type { StateKind } from '../data/states'

// Issue #360 (card_19): the shared empty, offline, error and locked states.

afterEach(() => vi.unstubAllGlobals())

// the component reads the page messages (window.__messages) the way the app does
async function render(props: Record<string, unknown>, messages?: Record<string, string>) {
  if (messages) vi.stubGlobal('window', { __messages: messages })
  const app = createSSRApp({ render: () => h(StateView, props as { kind: StateKind }) })
  app.config.globalProperties.__ = __
  return renderToString(app)
}

describe('StateView', () => {
  const kinds: StateKind[] = ['empty', 'offline', 'error', 'locked']

  it('draws every kind with its icon', async () => {
    const icons = {
      empty: 'lucide-inbox',
      offline: 'lucide-wifi-off',
      error: 'lucide-circle-alert',
      locked: 'lucide-lock',
    }
    for (const kind of kinds) {
      const html = await render({ kind })
      expect(html).toContain(`data-state-kind="${kind}"`)
      expect(html).toContain(icons[kind])
    }
  })

  it('announces an error as an alert and the others as a status', async () => {
    expect(await render({ kind: 'error' })).toContain('role="alert"')
    for (const kind of ['empty', 'offline', 'locked'] as const)
      expect(await render({ kind })).toContain('role="status"')
  })

  it('shows its own message instead of the default', async () => {
    const html = await render({ kind: 'error', message: 'The server said no' })
    expect(html).toContain('The server said no')
    expect(html).not.toContain('Try again in a moment.')
  })

  it('offers the retry button only when asked', async () => {
    expect(await render({ kind: 'offline' })).not.toContain('data-testid="retry"')
    expect(await render({ kind: 'offline', retry: true })).toContain('data-testid="retry"')
  })

  it('is translated through the Card Mobile context', async () => {
    const html = await render(
      { kind: 'offline' },
      { 'You are offline:Card Mobile': 'أنت غير متصل' },
    )
    expect(html).toContain('أنت غير متصل')
  })

  it('draws the locked period with its message', async () => {
    const html = await render({ kind: 'locked' })
    expect(html).toContain('This period is locked')
    expect(html).toContain('The accounting period is closed')
  })
})

describe('right-to-left, touch and money rules of the new screens', () => {
  const PHYSICAL = /\b(?:m|p)[lr]-\d|\b(?:left|right)-\d|\btext-(?:left|right)\b|\brounded-[lr]\b/
  for (const [name, source] of Object.entries({
    StateView: StateViewSource,
    NotificationBell: BellSource,
    Notifications: NotificationsSource,
  })) {
    it(`${name} uses logical sides only and shows no money`, () => {
      expect(source).not.toMatch(PHYSICAL)
      expect(source).not.toMatch(/amount|currency|revenue|price/i)
    })
  }

  it('the touch targets are at least 44 px and the motion classes are the reduced-motion aware ones', () => {
    expect(NotificationsSource).toContain('min-h-11')
    expect(BellSource).toContain('size-11')
    // .fade-in and .rise are switched off by prefers-reduced-motion in motion.css
    expect(StateViewSource).toContain('fade-in')
  })
})
