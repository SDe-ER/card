import { afterEach, describe, expect, it, vi } from 'vitest'
import { nextTick, ref } from 'vue'
import { useCountUp } from './useCountUp'

// The unit project runs in node: requestAnimationFrame and matchMedia are stubbed by hand.
function stubFrames() {
  let time = 0
  let queued: ((now: number) => void) | null = null
  vi.stubGlobal('requestAnimationFrame', (cb: (now: number) => void) => {
    queued = cb
    return 1
  })
  vi.stubGlobal('cancelAnimationFrame', () => (queued = null))
  return {
    tick(ms: number) {
      time += ms
      const cb = queued
      queued = null
      cb?.(time)
    },
    pending: () => queued !== null,
  }
}

afterEach(() => vi.unstubAllGlobals())

describe('useCountUp', () => {
  it('counts from zero up to the target and stops there', async () => {
    const frames = stubFrames()
    const shown = useCountUp(ref(40), 600)
    expect(shown.value).toBe(0)
    frames.tick(1) // first frame sets the start time
    frames.tick(300)
    expect(shown.value).toBeGreaterThan(0)
    expect(shown.value).toBeLessThan(40)
    frames.tick(400)
    expect(shown.value).toBe(40)
    expect(frames.pending()).toBe(false)
  })

  it('counts on from the shown number when the target changes', async () => {
    const frames = stubFrames()
    const target = ref(10)
    const shown = useCountUp(target, 600)
    frames.tick(1)
    frames.tick(700)
    expect(shown.value).toBe(10)
    target.value = 30
    await nextTick()
    frames.tick(1)
    frames.tick(700)
    expect(shown.value).toBe(30)
  })

  it('shows the final number at once with prefers-reduced-motion', () => {
    const frames = stubFrames()
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduce') }))
    const shown = useCountUp(ref(25))
    expect(shown.value).toBe(25)
    expect(frames.pending()).toBe(false)
  })

  it('shows the final number at once without requestAnimationFrame', () => {
    expect(useCountUp(ref(7)).value).toBe(7)
  })
})
