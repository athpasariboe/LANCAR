import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { missingConfig } from './config'
import ConfigError from './ConfigError.jsx'

const root = createRoot(document.getElementById('root'))

if (missingConfig.length > 0) {
  root.render(<ConfigError missing={missingConfig} />)
} else {
  // App (dan klien Supabase) baru dimuat setelah konfigurasi dipastikan lengkap.
  import('./App.jsx').then(({ default: App }) => {
    root.render(
      <StrictMode>
        <App />
      </StrictMode>,
    )
  })
}
