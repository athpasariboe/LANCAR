import { useState, useRef, useEffect, useMemo } from 'react'
import { useAuth } from '../AuthContext'
import Navbar from '../components/Navbar'
import { api, fetchWithRetry } from '../utils/apiClient'
import './UploadPWA.css'

// Daftar kelurahan resmi (Kepmendagri 2025, 267 kelurahan DKI Jakarta) diambil
// dari backend: /api/wilayah/kelurahan. Yang dikirim saat upload adalah kodenya.
const shortKota = (kota) => kota.replace(/^(Kota|Kabupaten) Administrasi /, '')

const JAKARTA_CENTER = { latitude: -6.2088, longitude: 106.8456 }

const SEVERITY_LABELS = {
  clear:             { label: 'Bersih',          color: '#27500A', bg: '#EAF3DE', icon: '✅' },
  partial:           { label: 'Sebagian',         color: '#633806', bg: '#FAEEDA', icon: '⚠️' },
  blocked:           { label: 'Tersumbat',        color: '#A32D2D', bg: '#FCEBEB', icon: '🔴' },
  severely_blocked:  { label: 'Sangat Tersumbat', color: '#7B1D1D', bg: '#FEE2E2', icon: '🚨' },
}

const RISK_LABELS = {
  low:      { label: 'Rendah',  color: '#27500A', bg: '#EAF3DE' },
  moderate: { label: 'Sedang',  color: '#633806', bg: '#FAEEDA' },
  high:     { label: 'Tinggi',  color: '#A32D2D', bg: '#FCEBEB' },
  critical: { label: 'Kritis',  color: '#7B1D1D', bg: '#FEE2E2' },
}

const LOADING_STEPS = [
  'Mengunggah foto...',
  'AI menganalisis gambar...',
  'Menghitung tingkat sumbatan...',
  'Menyimpan laporan...'
]

export default function UploadPWA() {
  const { profile } = useAuth()
  const fileInputRef = useRef(null)

  const isDlhRole = profile?.role === 'dlh_manager' || profile?.role === 'dlh_operator'
  const backHref = isDlhRole ? '/' : '/history'

  const [file, setFile]             = useState(null)
  const [preview, setPreview]       = useState(null)
  const [kelurahan, setKelurahan]   = useState('')
  const [note, setNote]             = useState('')
  const [loading, setLoading]       = useState(false)
  const [loadingStep, setLoadingStep] = useState(0)
  const [result, setResult]         = useState(null)
  const [error, setError]           = useState(null)
  const [fieldErrors, setFieldErrors] = useState({})
  const [dragActive, setDragActive] = useState(false)

  const [coords, setCoords]         = useState(JAKARTA_CENTER)
  const [gpsStatus, setGpsStatus]   = useState('idle') // idle | loading | success | error

  const [wilayah, setWilayah]           = useState([])   // [{kode, kelurahan, kecamatan, kota}]
  const [wilayahError, setWilayahError] = useState(false)
  const [areaSearch, setAreaSearch]     = useState('')
  const [areaOpen, setAreaOpen]         = useState(false)

  useEffect(() => {
    fetchWithRetry('/api/wilayah/kelurahan')
      .then(res => setWilayah(res.data.kelurahan || []))
      .catch(() => setWilayahError(true))
  }, [])

  // `kelurahan` menyimpan kode Kepmendagri yang dipilih.
  const selectedArea = wilayah.find(w => w.kode === kelurahan)
  const kecamatan = selectedArea ? `${selectedArea.kecamatan}, ${shortKota(selectedArea.kota)}` : ''

  // Saran: nama kelurahan yang diawali teks pencarian dulu, lalu yang memuatnya,
  // lalu kelurahan di kecamatan yang namanya cocok. Maksimal 8.
  const MAX_SUGGESTIONS = 8
  const suggestions = useMemo(() => {
    const q = areaSearch.trim().toLowerCase()
    if (!q) return []
    const rank = (w) => {
      const kel = w.kelurahan.toLowerCase()
      if (kel.startsWith(q)) return 0
      if (kel.includes(q)) return 1
      if (w.kecamatan.toLowerCase().includes(q)) return 2
      return -1
    }
    return wilayah
      .map(w => [rank(w), w])
      .filter(([r]) => r >= 0)
      .sort((a, b) => a[0] - b[0] || a[1].kelurahan.localeCompare(b[1].kelurahan))
      .map(([, w]) => w)
  }, [wilayah, areaSearch])

  const selectArea = (w) => {
    setKelurahan(w.kode)
    setAreaSearch(w.kelurahan)
    setAreaOpen(false)
    setFieldErrors(p => ({ ...p, kelurahan: null }))
  }

  const onAreaInput = (value) => {
    setAreaSearch(value)
    setKelurahan('')          // mengubah teks = pilihan lama batal
    setAreaOpen(true)
  }

  const onAreaKeyDown = (e) => {
    if (e.key === 'Enter' && suggestions.length > 0) {
      e.preventDefault()
      selectArea(suggestions[0])
    } else if (e.key === 'Escape') {
      setAreaOpen(false)
    }
  }

  // Kalau teks yang diketik persis satu nama kelurahan, pilih otomatis saat keluar dari kotak.
  const onAreaBlur = () => {
    setAreaOpen(false)
    if (!kelurahan) {
      const exact = wilayah.filter(w => w.kelurahan.toLowerCase() === areaSearch.trim().toLowerCase())
      if (exact.length === 1) selectArea(exact[0])
    }
  }

  const useMyLocation = () => {
    if (!navigator.geolocation) {
      setGpsStatus('error')
      return
    }
    setGpsStatus('loading')
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setCoords({ latitude: pos.coords.latitude, longitude: pos.coords.longitude })
        setGpsStatus('success')
      },
      () => setGpsStatus('error'),
      { enableHighAccuracy: true, timeout: 10000 }
    )
  }

  const validateFile = (f) => {
    if (!f) return 'Pilih foto terlebih dahulu.'
    if (!['image/jpeg', 'image/png', 'image/jpg'].includes(f.type)) {
      return 'Format file harus JPG atau PNG.'
    }
    if (f.size > 5 * 1024 * 1024) {
      return 'Ukuran file maksimal 5MB. File kamu ' + (f.size / 1024 / 1024).toFixed(1) + 'MB.'
    }
    return null
  }

  const processFile = (f) => {
    const err = validateFile(f)
    if (err) {
      setError(err)
      return
    }
    setError(null)
    setFile(f)
    setPreview(URL.createObjectURL(f))
    setResult(null)
  }

  const handleFileChange = (e) => {
    const f = e.target.files[0]
    if (f) processFile(f)
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setDragActive(false)
    const f = e.dataTransfer.files[0]
    if (f) processFile(f)
  }

  const handleDragOver = (e) => {
    e.preventDefault()
    setDragActive(true)
  }

  const handleDragLeave = (e) => {
    e.preventDefault()
    setDragActive(false)
  }

  const validateForm = () => {
    const errs = {}
    if (!file) errs.file = 'Foto wajib diupload'
    if (!kelurahan) errs.kelurahan = 'Kelurahan wajib dipilih'
    setFieldErrors(errs)
    return Object.keys(errs).length === 0
  }

  const handleSubmit = async () => {
    setError(null)
    if (!validateForm()) {
      setError('Mohon lengkapi semua field yang wajib diisi (bertanda *).')
      return
    }

    setLoading(true)
    setLoadingStep(0)

    // animasi step loading
    const stepInterval = setInterval(() => {
      setLoadingStep(prev => (prev < LOADING_STEPS.length - 1 ? prev + 1 : prev))
    }, 900)

    const formData = new FormData()
    formData.append('file', file)
    // Koordinat hanya dikirim kalau GPS perangkat berhasil. Kalau tidak, backend
    // memakai GPS dari data foto (lalu menghapusnya dari file) atau titik perkiraan.
    if (gpsStatus === 'success') {
      formData.append('latitude', coords.latitude)
      formData.append('longitude', coords.longitude)
    }
    formData.append('kelurahan_kode', kelurahan)
    if (note) formData.append('reporter_note', note.trim())
    // Identitas pelapor tidak dikirim lewat form: backend membacanya dari token login.

    try {
      const res = await api.post('/api/detection/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 30000
      })
      setResult(res.data)
    } catch (err) {
      if (err.code === 'ECONNABORTED') {
        setError('Koneksi timeout. Periksa internet kamu dan coba lagi.')
      } else if (err.response) {
        setError(err.response.data?.detail || 'Server menolak permintaan. Coba lagi.')
      } else if (err.request) {
        setError('Tidak bisa terhubung ke server. Periksa koneksi internet kamu.')
      } else {
        setError('Terjadi kesalahan tak terduga. Coba lagi.')
      }
    } finally {
      clearInterval(stepInterval)
      setLoading(false)
      setLoadingStep(0)
    }
  }

  const handleReset = () => {
    setFile(null)
    setPreview(null)
    setKelurahan('')
    setNote('')
    setResult(null)
    setError(null)
    setFieldErrors({})
    setCoords(JAKARTA_CENTER)
    setGpsStatus('idle')
  }

  const removePhoto = (e) => {
    e.stopPropagation()
    setFile(null)
    setPreview(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  return (
    <div className="pwa-wrap">
      <Navbar title="Upload Foto Drainase" backHref={backHref} />

      <div className="pwa-body">
        <h2 className="pwa-heading">Laporkan Drainase Tersumbat</h2>
        <p className="pwa-sub">Foto drainase di sekitar kamu dan bantu DKI Jakarta cegah banjir</p>

        {/* LOADING STATE */}
        {loading && (
          <div className="loading-card">
            <div className="loading-spinner"></div>
            <div className="loading-text">{LOADING_STEPS[loadingStep]}</div>
            <div className="loading-progress">
              <div
                className="loading-progress-fill"
                style={{ width: `${((loadingStep + 1) / LOADING_STEPS.length) * 100}%` }}
              />
            </div>
          </div>
        )}

        {/* RESULT */}
        {!loading && result && (
          <div className="result-card">
            <div className="result-icon">✅</div>
            <div className="result-title">Laporan Berhasil Dikirim!</div>
            <div className="result-msg">{result.message}</div>
            <div className="result-badges">
              {result.severity_class && (
                <span className="result-badge" style={{
                  background: SEVERITY_LABELS[result.severity_class]?.bg,
                  color: SEVERITY_LABELS[result.severity_class]?.color
                }}>
                  {SEVERITY_LABELS[result.severity_class]?.icon} {SEVERITY_LABELS[result.severity_class]?.label}
                </span>
              )}
              {result.risk_level && (
                <span className="result-badge" style={{
                  background: RISK_LABELS[result.risk_level]?.bg,
                  color: RISK_LABELS[result.risk_level]?.color
                }}>
                  Risiko: {RISK_LABELS[result.risk_level]?.label}
                </span>
              )}
              {result.blockage_percentage !== undefined && result.blockage_percentage !== null && (
                <span className="result-badge" style={{ background: '#f1f5f9', color: '#1F4E79' }}>
                  {result.blockage_percentage}% tersumbat
                </span>
              )}
            </div>
            <p className="result-note">Petugas DLH sudah diberitahu. Terima kasih telah membantu! 🙏</p>
            <div className="result-actions">
              <button className="btn-reset" onClick={handleReset}>📷 Kirim Laporan Lain</button>
              <a href="/history" className="btn-view-history">📋 Lihat Riwayat</a>
            </div>
          </div>
        )}

        {/* FORM */}
        {!loading && !result && (
          <>
            <label
              className={`upload-zone ${dragActive ? 'drag-active' : ''} ${fieldErrors.file ? 'field-error' : ''}`}
              onDrop={handleDrop}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
            >
              {preview ? (
                <div className="upload-preview-wrap">
                  <img src={preview} alt="preview" className="upload-preview" />
                  <button className="btn-remove-photo" onClick={removePhoto} type="button">✕ Ganti Foto</button>
                </div>
              ) : (
                <div className="upload-placeholder">
                  <div className="upload-icon">📸</div>
                  <div className="upload-label">Ketuk untuk ambil foto</div>
                  <div className="upload-sub">atau seret foto ke sini • JPG/PNG maks 5MB</div>
                </div>
              )}
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                capture="environment"
                onChange={handleFileChange}
                style={{ display: 'none' }}
              />
            </label>
            {fieldErrors.file && <div className="field-error-text">⚠️ {fieldErrors.file}</div>}

            <div className="form-group">
              <label className="form-label">Kelurahan <span className="required">*</span></label>
              <div className="area-picker">
                <input
                  className={`form-input ${fieldErrors.kelurahan ? 'input-error' : ''} ${selectedArea ? 'area-selected' : ''}`}
                  type="text"
                  role="combobox"
                  aria-expanded={areaOpen && suggestions.length > 0}
                  aria-controls="area-suggestions"
                  autoComplete="off"
                  value={areaSearch}
                  onChange={e => onAreaInput(e.target.value)}
                  onFocus={() => setAreaOpen(true)}
                  onBlur={onAreaBlur}
                  onKeyDown={onAreaKeyDown}
                  placeholder={wilayahError ? 'Gagal memuat daftar kelurahan'
                    : wilayah.length === 0 ? 'Memuat daftar kelurahan...'
                    : 'Ketik nama kelurahan, mis. Pluit'}
                  disabled={wilayah.length === 0}
                />
                {areaOpen && suggestions.length > 0 && (
                  <ul className="area-suggestions" id="area-suggestions" role="listbox">
                    {suggestions.slice(0, MAX_SUGGESTIONS).map(w => (
                      <li key={w.kode} role="option" aria-selected={w.kode === kelurahan}>
                        {/* onMouseDown supaya terpilih sebelum input kehilangan fokus */}
                        <button type="button" className="area-option"
                          onMouseDown={e => { e.preventDefault(); selectArea(w) }}>
                          <span className="area-option-name">{w.kelurahan}</span>
                          <span className="area-option-sub">Kec. {w.kecamatan}, {shortKota(w.kota)}</span>
                        </button>
                      </li>
                    ))}
                    {suggestions.length > MAX_SUGGESTIONS && (
                      <li className="area-more">+{suggestions.length - MAX_SUGGESTIONS} lainnya — ketik lebih lengkap</li>
                    )}
                  </ul>
                )}
                {areaOpen && areaSearch.trim() && suggestions.length === 0 && wilayah.length > 0 && (
                  <div className="area-suggestions area-empty">Tidak ada kelurahan "{areaSearch.trim()}" di DKI Jakarta.</div>
                )}
              </div>
              {!selectedArea && areaSearch.trim() && !areaOpen && suggestions.length > 0 && (
                <div className="gps-status idle">Pilih salah satu kelurahan dari daftar saran.</div>
              )}
              {wilayahError && <div className="field-error-text">⚠️ Daftar kelurahan tidak bisa dimuat. Periksa koneksi lalu muat ulang halaman.</div>}
              {fieldErrors.kelurahan && <div className="field-error-text">⚠️ {fieldErrors.kelurahan}</div>}
            </div>

            <div className="form-group">
              <label className="form-label">Kecamatan</label>
              <input
                className="form-input"
                value={kecamatan}
                placeholder="Otomatis terisi setelah pilih kelurahan"
                disabled
              />
            </div>

            <div className="form-group">
              <label className="form-label">Lokasi GPS <span className="optional">(opsional, tapi disarankan)</span></label>
              <button type="button" className="btn-gps" onClick={useMyLocation} disabled={gpsStatus === 'loading'}>
                {gpsStatus === 'loading' ? '📍 Mencari lokasi...' : '📍 Gunakan Lokasi Saya'}
              </button>
              {gpsStatus === 'success' && (
                <div className="gps-status success">✓ Lokasi terkunci ({coords.latitude.toFixed(4)}, {coords.longitude.toFixed(4)})</div>
              )}
              {gpsStatus === 'error' && (
                <div className="gps-status error">⚠️ Gagal ambil lokasi GPS. Lokasi akan diambil dari data foto (kalau ada), atau dipakai titik perkiraan.</div>
              )}
              {gpsStatus === 'idle' && (
                <div className="gps-status idle">Belum diaktifkan — lokasi akan diambil dari data foto (kalau ada), atau dipakai titik perkiraan.</div>
              )}
              <div className="gps-status idle">🔒 Data lokasi & metadata lain di dalam file foto dihapus sebelum foto disimpan.</div>
            </div>

            <div className="form-group">
              <label className="form-label">Keterangan <span className="optional">(opsional)</span></label>
              <textarea
                className="form-input form-textarea"
                placeholder="Contoh: drainase di depan pasar, sudah 3 hari tidak mengalir..."
                value={note}
                onChange={e => setNote(e.target.value)}
                maxLength={200}
              />
              <div className="char-counter">{note.length}/200</div>
            </div>

            {error && (
              <div className="error-box">
                <span>⚠️</span>
                <span>{error}</span>
              </div>
            )}

            <button className="btn-submit" onClick={handleSubmit}>
              🚀 Kirim Laporan
            </button>
          </>
        )}
      </div>
    </div>
  )
}
