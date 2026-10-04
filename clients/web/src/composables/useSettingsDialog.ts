import { ref } from 'vue'

/** One settings dialog for the whole app, opened from the menu or any screen's header. */
const open = ref(false)

export function useSettingsDialog() {
  return { open, show: () => (open.value = true) }
}
