// Semua alamat layanan diambil dari frontend/.env (lihat .env.example).
// Tidak ada nilai default: kalau belum diisi, aplikasi menampilkan pesan
// "Konfigurasi belum lengkap" (lihat main.jsx), bukan diam-diam memakai
// backend/Supabase orang lain.

const read = (name) => (import.meta.env[name] || '').trim()

export const API_URL           = read('VITE_API_URL').replace(/\/+$/, '')
export const SUPABASE_URL      = read('VITE_SUPABASE_URL').replace(/\/+$/, '')
export const SUPABASE_ANON_KEY = read('VITE_SUPABASE_ANON_KEY')

export const missingConfig = [
  ['VITE_API_URL', API_URL],
  ['VITE_SUPABASE_URL', SUPABASE_URL],
  ['VITE_SUPABASE_ANON_KEY', SUPABASE_ANON_KEY],
].filter(([, value]) => !value).map(([name]) => name)
