import { createApp } from 'vue'
import axios from 'axios'
import App from './App.vue'
import router from './router/index.js'

axios.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

axios.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && !error.config?.url?.includes('/api/admin/login')) {
      sessionStorage.clear()
      router.replace('/?timeout=true')
    }
    return Promise.reject(error)
  }
)

// 1. Estilos y Scripts de Bootstrap
import 'bootstrap/dist/css/bootstrap.min.css'
import 'bootstrap/dist/js/bootstrap.bundle.min.js'

// 2. Íconos de Bootstrap
import 'bootstrap-icons/font/bootstrap-icons.css'

const app = createApp(App)
app.use(router) 
app.mount('#app')