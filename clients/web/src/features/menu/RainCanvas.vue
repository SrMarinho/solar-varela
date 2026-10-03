<script setup lang="ts">
import { useDocumentVisibility } from '@vueuse/core'
import { Application, Graphics } from 'pixi.js'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { usePreferencesStore } from '@/stores/preferences'

/** Single atmospheric effect of the app (design system): blurred rain, pausable. */
const host = ref<HTMLDivElement | null>(null)
const preferences = usePreferencesStore()
const visibility = useDocumentVisibility()
let app: Application | null = null
let destroyed = false

interface Drop {
  x: number
  y: number
  len: number
  speed: number
  alpha: number
}

onMounted(async () => {
  if (!host.value) return
  const instance = new Application()
  await instance.init({
    resizeTo: host.value,
    backgroundAlpha: 0,
    antialias: true,
    autoDensity: true,
  })
  if (destroyed) {
    instance.destroy(true)
    return
  }
  app = instance
  host.value.appendChild(instance.canvas)

  const layer = new Graphics()
  instance.stage.addChild(layer)
  const drops: Drop[] = []
  const spawn = (initial = false): Drop => ({
    x: Math.random() * instance.screen.width * 1.2,
    y: initial ? Math.random() * instance.screen.height : -40,
    len: 12 + Math.random() * 26,
    speed: 7 + Math.random() * 9,
    alpha: 0.08 + Math.random() * 0.22,
  })
  for (let i = 0; i < 220; i++) drops.push(spawn(true))

  instance.ticker.add((ticker) => {
    layer.clear()
    for (const drop of drops) {
      drop.y += drop.speed * ticker.deltaTime
      drop.x -= drop.speed * 0.18 * ticker.deltaTime
      if (drop.y > instance.screen.height + 40) Object.assign(drop, spawn())
      layer.moveTo(drop.x, drop.y).lineTo(drop.x - drop.len * 0.18, drop.y + drop.len)
      layer.stroke({ color: 0xc9d6e3, alpha: drop.alpha, width: 1 })
    }
  })
  sync()
})

function sync() {
  if (!app) return
  const shouldRun = !preferences.reducedMotion && visibility.value === 'visible'
  if (shouldRun) app.ticker.start()
  else app.ticker.stop()
  app.canvas.style.display = preferences.reducedMotion ? 'none' : 'block'
}

watch([() => preferences.reducedMotion, visibility], sync)

onBeforeUnmount(() => {
  destroyed = true
  app?.destroy(true, { children: true })
  app = null
})
</script>

<template>
  <div ref="host" class="rain" aria-hidden="true" />
</template>

<style scoped>
.rain {
  position: absolute;
  inset: 0;
  pointer-events: none;
  filter: blur(0.6px);
}
</style>
