import './boot'
import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { appName } from './lib/app'
import { initMonitoring } from './lib/monitoring'
import { isNativeBuild } from './lib/native'
import { setupPush } from './lib/push'
import { setupPwa } from './lib/pwa'
import { setupNativeShell } from './lib/shell'
import './index.css'

document.title = appName
const app = createApp(App).use(router)
initMonitoring(app, router)
// The store apps have no service worker and no "install the app" banner.
if (!isNativeBuild) setupPwa()
setupNativeShell(router)
setupPush(router)
app.mount('#app')
