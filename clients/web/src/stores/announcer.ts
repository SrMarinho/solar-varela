import { defineStore } from 'pinia'
import { ref } from 'vue'

/** How long an announcement stays in the live region before it is cleared. */
const CLEAR_AFTER_MS = 5000

/** Screen-reader announcements (GDD 7.8): polite for public events, assertive for "your turn". */
export const useAnnouncerStore = defineStore('announcer', () => {
  const polite = ref('')
  const assertive = ref('')
  const timers = new Map<typeof polite, number>()

  function say(text: string, urgent = false) {
    const target = urgent ? assertive : polite
    target.value = ''
    window.clearTimeout(timers.get(target))
    window.setTimeout(() => (target.value = text), 30)
    // Stale text would otherwise linger as if it still applied.
    timers.set(
      target,
      window.setTimeout(() => {
        if (target.value === text) target.value = ''
      }, CLEAR_AFTER_MS),
    )
  }

  return { polite, assertive, say }
})
