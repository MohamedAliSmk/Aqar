import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { appName } from './lib/app'
import { initMonitoring } from './lib/monitoring'
import { setupPwa } from './lib/pwa'
import './index.css'

document.title = appName
const app = createApp(App).use(router)
initMonitoring(app, router)
setupPwa()
app.mount('#app')
