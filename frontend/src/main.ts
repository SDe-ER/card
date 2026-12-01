import { createApp } from 'vue'
import App from './App.vue'
import { __ } from './i18n'
import { listenForInstallPrompt } from './install'
import { router } from './router'
import { startServiceWorker } from './update'
import './style.css'

// Language and direction come from the boot data before the first render.
document.documentElement.lang = window.lang || 'en'
document.documentElement.dir = window.dir || 'ltr'

listenForInstallPrompt()

const app = createApp(App)
app.config.globalProperties.__ = __
app.use(router)
router.isReady().then(() => app.mount('#app'))

if ('serviceWorker' in navigator) startServiceWorker(navigator.serviceWorker, window.location)
