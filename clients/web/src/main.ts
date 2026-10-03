import './styles/base.css'
// Lets PixiJS run under a strict CSP (no 'unsafe-eval').
import 'pixi.js/unsafe-eval'

import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createPinia } from 'pinia'
import { createApp } from 'vue'

import App from './App.vue'
import router from './router'

const app = createApp(App)

app.use(createPinia())
app.use(router)
app.use(VueQueryPlugin, {
  queryClient: new QueryClient({
    defaultOptions: { queries: { refetchOnWindowFocus: false } },
  }),
})

app.mount('#app')
