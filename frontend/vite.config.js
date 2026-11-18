import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  // Dari frontend/.env — tidak ada default (lihat src/config.js).
  const apiUrl = (env.VITE_API_URL || '').trim().replace(/\/+$/, '')

  return {
    plugins: [
      react(),
      VitePWA({
        registerType: 'autoUpdate',
        includeAssets: ['icon-192.png', 'icon-512.png', 'apple-touch-icon.png'],
        manifest: {
          name: 'LANCAR — Lapor Saluran & Drainase Warga',
          short_name: 'LANCAR',
          description: 'Lapor saluran & drainase tersumbat di DKI Jakarta: warga memotret, AI menilai, DLH menindaklanjuti',
          start_url: '/upload',
          scope: '/',
          display: 'standalone',
          orientation: 'portrait',
          background_color: '#f0f4f8',
          theme_color: '#1F4E79',
          icons: [
            { src: 'icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any maskable' },
            { src: 'icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any maskable' },
          ],
        },
        workbox: {
          // Cache halaman/JS/CSS statis otomatis (app shell) supaya bisa dibuka walau offline.
          // Respons API TIDAK di-cache: isinya data yang butuh login, dan cache
          // service worker tetap ada di perangkat setelah logout (bisa terbaca
          // pengguna berikutnya di HP/komputer yang sama).
          runtimeCaching: [
            {
              urlPattern: ({ url }) => apiUrl !== '' && url.origin === apiUrl,
              handler: 'NetworkOnly',
            },
          ],
        },
      }),
    ],
  }
})