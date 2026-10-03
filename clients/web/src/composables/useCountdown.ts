import { useIntervalFn } from '@vueuse/core'
import { computed, ref, type MaybeRefOrGetter, toValue } from 'vue'

import { useMatchStore } from '@/stores/match'

export type TimerLevel = 'normal' | 'alerta' | 'critico' | 'pausado'

/** Remaining seconds to a server deadline, using the measured clock offset (GDD 7.7). */
export function useCountdown(deadline: MaybeRefOrGetter<number | null | undefined>) {
  const match = useMatchStore()
  const now = ref(match.serverNow())
  useIntervalFn(() => (now.value = match.serverNow()), 250)

  const remaining = computed(() => {
    const d = toValue(deadline)
    return d == null ? null : Math.max(0, d - now.value)
  })
  const level = computed<TimerLevel>(() => {
    const r = remaining.value
    if (r == null) return 'pausado'
    if (r <= 5) return 'critico'
    if (r <= 15) return 'alerta'
    return 'normal'
  })
  const label = computed(() => {
    const r = remaining.value
    if (r == null) return '∞'
    const s = Math.ceil(r)
    return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
  })
  return { remaining, level, label }
}
