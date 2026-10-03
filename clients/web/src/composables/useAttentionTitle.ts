import { useDocumentVisibility, useIntervalFn } from '@vueuse/core'
import { computed, onBeforeUnmount, watch, type Ref } from 'vue'

/**
 * Blinks the tab title while the player must act and the tab is in the background,
 * so a slow table does not leave anyone waiting on a hidden tab.
 */
export function useAttentionTitle(message: Ref<string | null>) {
  const original = document.title
  const visibility = useDocumentVisibility()
  const active = computed(() => !!message.value && visibility.value === 'hidden')
  let on = false

  const { pause, resume } = useIntervalFn(
    () => {
      on = !on
      document.title = on ? `● ${message.value}` : original
    },
    1000,
    { immediate: false },
  )

  watch(
    active,
    (value) => {
      if (value) resume()
      else {
        pause()
        on = false
        document.title = original
      }
    },
    { immediate: true },
  )
  onBeforeUnmount(() => {
    pause()
    document.title = original
  })
}
