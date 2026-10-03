import { defineStore } from 'pinia'
import { ref } from 'vue'

/** Screen-reader announcements (GDD 7.8): polite for public events, assertive for "your turn". */
export const useAnnouncerStore = defineStore('announcer', () => {
  const polite = ref('')
  const assertive = ref('')

  function say(text: string, urgent = false) {
    const target = urgent ? assertive : polite
    target.value = ''
    window.setTimeout(() => (target.value = text), 30)
  }

  return { polite, assertive, say }
})
