import { onBeforeUnmount, ref, watch, type Ref } from 'vue'

const DURATION_MS = 600

export function prefersReducedMotion(): boolean {
  return typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches
}

// Counts from the shown number to `target` with requestAnimationFrame (ease-out, no library). With
// reduced motion, or without requestAnimationFrame, the final number shows at once.
export function useCountUp(target: Ref<number>, duration = DURATION_MS): Ref<number> {
  const shown = ref(0)
  let frame = 0

  function stop() {
    if (frame && typeof cancelAnimationFrame === 'function') cancelAnimationFrame(frame)
    frame = 0
  }

  function run(to: number) {
    stop()
    if (
      prefersReducedMotion() ||
      typeof requestAnimationFrame !== 'function' ||
      !duration ||
      !Number.isFinite(to)
    ) {
      shown.value = to
      return
    }
    const from = shown.value
    let start = 0
    const step = (now: number) => {
      start ||= now
      const t = Math.min((now - start) / duration, 1)
      shown.value = Math.round(from + (to - from) * (1 - (1 - t) ** 3))
      frame = t < 1 ? requestAnimationFrame(step) : 0
    }
    frame = requestAnimationFrame(step)
  }

  watch(target, run, { immediate: true })
  onBeforeUnmount(stop)
  return shown
}
