import { defineStore } from 'pinia'
import { ref } from 'vue'

export type ToastKind = 'info' | 'sucesso' | 'alerta' | 'erro'

export interface Toast {
  id: number
  kind: ToastKind
  text: string
}

export const useToastStore = defineStore('toasts', () => {
  const items = ref<Toast[]>([])
  let nextId = 1

  function push(text: string, kind: ToastKind = 'info', ttl = 4000) {
    const id = nextId++
    items.value = [...items.value.slice(-3), { id, kind, text }]
    window.setTimeout(() => dismiss(id), ttl)
  }

  function dismiss(id: number) {
    items.value = items.value.filter((t) => t.id !== id)
  }

  return { items, push, dismiss }
})
