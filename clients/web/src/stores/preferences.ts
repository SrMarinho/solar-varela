import { useLocalStorage, usePreferredDark, usePreferredReducedMotion } from '@vueuse/core'
import { defineStore } from 'pinia'
import { computed, watchEffect } from 'vue'

export type ThemeChoice = 'dark' | 'light' | 'system'
export type ConfirmMode = 'hold' | 'type'

export const usePreferencesStore = defineStore('preferences', () => {
  const theme = useLocalStorage<ThemeChoice>('sv.theme', 'dark')
  const reduceMotionChoice = useLocalStorage<'system' | 'on' | 'off'>('sv.reduceMotion', 'system')
  const confirmMode = useLocalStorage<ConfirmMode>('sv.confirmMode', 'hold')
  const notebookAutoMark = useLocalStorage<boolean>('sv.autoMark', true)

  const prefersDark = usePreferredDark()
  const prefersReduced = usePreferredReducedMotion()

  const resolvedTheme = computed<'dark' | 'light'>(() =>
    theme.value === 'system' ? (prefersDark.value ? 'dark' : 'light') : theme.value,
  )
  const reducedMotion = computed(() =>
    reduceMotionChoice.value === 'system'
      ? prefersReduced.value === 'reduce'
      : reduceMotionChoice.value === 'on',
  )

  watchEffect(() => {
    document.documentElement.dataset.theme = resolvedTheme.value
    document.documentElement.dataset.reducedMotion = String(reducedMotion.value)
  })

  return {
    theme,
    reduceMotionChoice,
    confirmMode,
    notebookAutoMark,
    resolvedTheme,
    reducedMotion,
  }
})
