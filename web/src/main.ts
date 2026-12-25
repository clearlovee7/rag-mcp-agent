import { createApp } from 'vue'
import App from './App.vue'
import router from './router'

import '@fontsource-variable/jetbrains-mono'
import 'element-plus/theme-chalk/dark/css-vars.css'
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'

import '@/styles/tokens.scss'

document.documentElement.classList.add('dark')

const app = createApp(App)
app.use(router)
app.mount('#app')
