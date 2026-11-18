import './pages/Login.css'

// Ditampilkan kalau variabel di frontend/.env belum diisi.
export default function ConfigError({ missing }) {
  return (
    <div className="login-wrap">
      <div className="login-card">
        <div className="login-header">
          <div className="login-logo">⚙️</div>
          <div className="login-title">Konfigurasi belum lengkap</div>
          <div className="login-sub">DRAIN-EYE belum tahu alamat backend atau Supabase yang dipakai.</div>
        </div>
        <div className="login-error">
          Variabel berikut belum diisi:
          <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
            {missing.map(name => <li key={name}><code>{name}</code></li>)}
          </ul>
        </div>
        <p style={{ fontSize: 12, color: '#374151', lineHeight: 1.6, marginTop: 16 }}>
          Salin <code>frontend/.env.example</code> menjadi <code>frontend/.env</code>, isi nilainya
          dari project Supabase dan backend kamu, lalu jalankan ulang <code>npm run dev</code>.
          Untuk deploy (mis. Vercel), isi variabel yang sama di pengaturan Environment Variables.
        </p>
      </div>
    </div>
  )
}
