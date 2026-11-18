import axios from 'axios'
import { API_URL } from '../config'
import { supabase } from '../supabase'

/**
 * Klien HTTP untuk backend DRAIN-EYE.
 * Setiap request otomatis membawa token login Supabase
 * (header Authorization: Bearer ...), yang dicek backend sebelum memberi data.
 */
export const api = axios.create({ baseURL: API_URL })

api.interceptors.request.use(async (config) => {
  const { data } = await supabase.auth.getSession()
  const token = data.session?.access_token
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Token habis / tidak sah -> kembali ke halaman login.
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401 && window.location.pathname !== '/login') {
      await supabase.auth.signOut()
      window.location.href = '/login'
    }
    return Promise.reject(error)
  },
)

/**
 * GET request dengan auto-retry (exponential backoff).
 * Berguna untuk hosting gratis yang bisa "tidur" dan butuh
 * 10-30 detik untuk bangun saat cold start.
 * Error 4xx (mis. belum login / tidak berhak) tidak di-retry.
 *
 * @param {string} url - path API, mis. '/api/dashboard/summary' (atau URL lengkap)
 * @param {object} options
 * @param {number} options.retries    - jumlah percobaan ulang (default 3, total 4x request)
 * @param {number} options.baseDelay  - delay awal dalam ms sebelum retry pertama (default 2000)
 * @param {number} options.timeout    - timeout per request dalam ms (default 10000)
 * @param {(attempt: number, maxRetries: number) => void} options.onRetry - callback tiap kali mau retry
 */
export async function fetchWithRetry(url, {
  retries = 3,
  baseDelay = 2000,
  timeout = 10000,
  onRetry,
} = {}) {
  let lastError

  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      return await api.get(url, { timeout })
    } catch (err) {
      lastError = err
      const status = err.response?.status
      if (attempt === retries || (status >= 400 && status < 500)) break
      onRetry?.(attempt + 1, retries)
      const delay = baseDelay * Math.pow(1.8, attempt) // 2s, 3.6s, 6.5s...
      await new Promise(resolve => setTimeout(resolve, delay))
    }
  }

  throw lastError
}
