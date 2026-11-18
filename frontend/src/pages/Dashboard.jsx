import { useState, useEffect } from 'react'
import axios from 'axios'
import { fetchWithRetry } from '../utils/apiClient'
import { MapContainer, TileLayer, GeoJSON } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import Navbar from '../components/Navbar'
import './Dashboard.css'

import { API_URL as API } from '../config'
const JAKARTA_CENTER = [-6.2088, 106.8456]

const priorityLabel = (p) => (p === 1 ? 'P1' : 'P2')

const riskColor = (level) => ({
  critical: '#E24B4A',
  high:     '#EF9F27',
  moderate: '#F5C842',
  low:      '#3B6D11',
}[level] || '#64748b')

const priorityStyle = (p) => ({
  P1: { background: '#FCEBEB', color: '#A32D2D' },
  P2: { background: '#FAEEDA', color: '#633806' },
  P3: { background: '#EAF3DE', color: '#27500A' },
}[p] || {})

const LEVEL_LABEL = { critical: 'Kritis', high: 'Tinggi', moderate: 'Sedang', low: 'Rendah', no_data: 'Belum ada data' }

// Nama kecamatan di GeoJSON ditulis kapital tanpa standar spasi ("PALMERAH"),
// nama resmi Kepmendagri bisa "Pal Merah" / "Kramatjati" -> bandingkan huruf saja.
const normName = (s) => (s || '').toUpperCase().replace(/[^A-Z]/g, '')

// ambil skor risiko tertinggi per kecamatan (satu kecamatan bisa punya beberapa kelurahan)
function aggregateByKecamatan(riskScores) {
  const byKecamatan = {}
  for (const r of riskScores || []) {
    const key = normName(r.kecamatan)
    if (!key) continue
    if (!byKecamatan[key] || r.risk_score > byKecamatan[key].risk_score) {
      byKecamatan[key] = r
    }
  }
  return byKecamatan
}

const fmtScore = (s) => (s === null || s === undefined ? '–' : Math.round(s))

function SkeletonCard() {
  return <div className="metric-card skeleton-card"><div className="skel-line w60"></div><div className="skel-line w80"></div></div>
}

export default function Dashboard() {
  const [summary, setSummary]   = useState(null)
  const [stats, setStats]       = useState(null)
  const [geoData, setGeoData]   = useState(null)
  const [loadingSummary, setLoadingSummary] = useState(true)
  const [loadingStats, setLoadingStats]     = useState(true)
  const [fetchError, setFetchError] = useState(false)
  const [retryStatus, setRetryStatus] = useState(null)

  const fetchData = () => {
    setFetchError(false)
    setRetryStatus(null)
    setLoadingSummary(true)
    setLoadingStats(true)

    const onRetry = (attempt, max) => setRetryStatus(`Menghubungkan ke server... (percobaan ${attempt}/${max})`)

    fetchWithRetry(`${API}/api/dashboard/summary`, { onRetry })
      .then(r => setSummary(r.data))
      .catch(() => setFetchError(true))
      .finally(() => { setLoadingSummary(false); setRetryStatus(null) })

    fetchWithRetry(`${API}/api/detection/stats`, { onRetry })
      .then(r => setStats(r.data))
      .catch(() => setFetchError(true))
      .finally(() => setLoadingStats(false))
  }

  useEffect(() => {
    fetchData()
    fetch('/data/jakarta_kecamatan.geojson')
      .then(r => r.json())
      .then(setGeoData)
      .catch(() => {})
  }, [])

  const kecamatanRisk = aggregateByKecamatan(summary?.risk_scores)
  const highAreas = summary?.total_high_risk_areas

  const geojsonStyle = (feature) => {
    const r = kecamatanRisk[normName(feature.properties.name)]
    return {
      fillColor: r ? riskColor(r.risk_level) : '#d1d5db',
      fillOpacity: r ? 0.65 : 0.2,
      color: '#ffffff',
      weight: 1.5,
    }
  }

  const onEachKecamatan = (feature, layer) => {
    const name = feature.properties.name
    const r = kecamatanRisk[normName(name)]
    layer.bindPopup(
      r
        ? `<strong>Kec. ${r.kecamatan}</strong><br/>Skor tertinggi: ${fmtScore(r.risk_score)}/100 (${LEVEL_LABEL[r.risk_level]})<br/>Kel. ${r.kelurahan}: ${r.explanation}`
        : `<strong>${name}</strong><br/>Belum ada data`
    )
  }

  return (
    <div className="dash-wrap">
      <Navbar title="Dashboard DLH DKI Jakarta" showClock showUpload />

      <div className="dash-body">

        <nav className="sidebar">
          <a href="/"         className="nav-item active">📊 Dashboard</a>
          <a href="/upload"   className="nav-item">📷 Upload Foto</a>
          <a href="/history"  className="nav-item">🕐 Riwayat</a>
          <a href="/alert"    className="nav-item">
            🔔 Alert {summary?.active_alerts?.length > 0 && <span className="nav-badge">{summary.active_alerts.length}</span>}
          </a>
          <a href="/analitik" className="nav-item">📈 Analitik</a>
          <a href="/peta"     className="nav-item">🗺️ Peta</a>
          <a href="/laporan"  className="nav-item">📄 Laporan</a>

          <div className="sidebar-footer">
            <div className="sf-status">
              <span className={`sf-status-dot ${fetchError ? 'offline' : 'online'}`} />
              {fetchError ? 'Server terputus' : 'Sistem online'}
            </div>

            <div className="sf-city-score">
              <div className="sf-city-score-val" style={{ color: highAreas ? '#A32D2D' : '#27500A' }}>{highAreas ?? '–'}</div>
              <div className="sf-city-score-lbl" style={{ color: highAreas ? '#A32D2D' : '#27500A' }}>
                Kelurahan risiko tinggi/kritis
                {summary && <><br />{summary.risk_scores.length} dari {summary.total_kelurahan} punya laporan</>}
              </div>
            </div>

            <div className="sf-version">LANCAR v1.0 · prototipe untuk DLH DKI Jakarta</div>
          </div>
        </nav>

        <main className="main-content">

          {/* RETRY STATUS */}
          {retryStatus && (
            <div className="retry-status-banner">🔄 {retryStatus}</div>
          )}

          {/* CONNECTION ERROR BANNER */}
          {fetchError && (
            <div className="conn-error-banner">
              <span>⚠️ Tidak bisa terhubung ke server. Data di bawah mungkin kosong atau belum terbaru.</span>
              <button onClick={fetchData} className="btn-retry-inline">🔄 Coba Lagi</button>
            </div>
          )}

          {/* METRIC CARDS */}
          <div className="metrics-row">
            {loadingSummary ? (
              <>
                <SkeletonCard /><SkeletonCard /><SkeletonCard /><SkeletonCard />
              </>
            ) : (
              <>
                <div className="metric-card">
                  <div className="metric-val red">{summary?.total_active_blockages ?? '–'}</div>
                  <div className="metric-lbl">Laporan belum ditangani</div>
                  <div className="metric-tag red-tag">Aktif</div>
                </div>
                <div className="metric-card">
                  <div className="metric-val amber">{summary?.total_high_risk_areas ?? '–'}</div>
                  <div className="metric-lbl">Kelurahan risiko tinggi/kritis</div>
                  <div className="metric-tag amber-tag">Skor ≥ 50</div>
                </div>
                <div className="metric-card">
                  <div className="metric-val green">{summary?.total_completed_today ?? '–'}</div>
                  <div className="metric-lbl">Selesai ditangani</div>
                  <div className="metric-tag green-tag">Hari ini</div>
                </div>
                <div className="metric-card">
                  <div className="metric-val">{summary?.total_citizen_reports ?? '–'}</div>
                  <div className="metric-lbl">Laporan warga</div>
                  <div className="metric-tag gray-tag">Total</div>
                </div>
              </>
            )}
          </div>

          <div className="grid-2">

            <div className="card">
              <div className="card-title">🗺️ Risk Score per Kecamatan</div>
              <div style={{ flex: 1, minHeight: 380, borderRadius: 10, overflow: 'hidden' }}>
                {geoData ? (
                  <MapContainer
                    center={JAKARTA_CENTER}
                    zoom={11}
                    scrollWheelZoom={false}
                    style={{ height: '380px', width: '100%' }}
                  >
                    <TileLayer
                      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                      url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                    />
                    <GeoJSON
                      key={JSON.stringify(kecamatanRisk)}
                      data={geoData}
                      style={geojsonStyle}
                      onEachFeature={onEachKecamatan}
                    />
                  </MapContainer>
                ) : (
                  <div className="empty-state-sm">Memuat peta...</div>
                )}
              </div>
              <div className="legend-row">
                <span className="legend-dot" style={{ background: '#E24B4A' }} /> <span>Kritis</span>
                <span className="legend-dot" style={{ background: '#EF9F27' }} /> <span>Tinggi</span>
                <span className="legend-dot" style={{ background: '#F5C842' }} /> <span>Sedang</span>
                <span className="legend-dot" style={{ background: '#3B6D11' }} /> <span>Aman</span>
                <span className="legend-dot" style={{ background: '#d1d5db' }} /> <span>Belum ada data</span>
              </div>
            </div>

            <div className="card">
              <div className="card-title">🔔 Alert Aktif</div>
              {!summary?.active_alerts?.length ? (
                <div className="empty-state-sm">✅ Tidak ada alert aktif saat ini</div>
              ) : (
                summary.active_alerts.map(a => (
                  <div key={a.alert_id} className="alert-row">
                    <div className="alert-dot" style={{ background: riskColor(a.risk_level) }} />
                    <div className="alert-body">
                      <div className="alert-title">{a.kelurahan} — Skor {Math.round(a.risk_score)}/100</div>
                      <div className="alert-msg">{a.message}</div>
                      <div className="alert-time">
                        {a.triggered_at && new Date(a.triggered_at).toLocaleString('id-ID', { hour: '2-digit', minute: '2-digit' })} WIB
                      </div>
                    </div>
                    <button className="btn-ack">Tandai</button>
                  </div>
                ))
              )}

              <div className="card-title" style={{ marginTop: 20 }}>📷 Klasifikasi AI (semua laporan)</div>
              {loadingStats ? (
                <div className="stats-grid">
                  <div className="stat-item skeleton-stat"></div>
                  <div className="stat-item skeleton-stat"></div>
                  <div className="stat-item skeleton-stat"></div>
                  <div className="stat-item skeleton-stat"></div>
                </div>
              ) : (
                <div className="stats-grid">
                  <div className="stat-item red-bg">
                    <div className="stat-val">{stats?.severely_blocked ?? '–'}</div>
                    <div className="stat-lbl">Sangat Tersumbat</div>
                  </div>
                  <div className="stat-item amber-bg">
                    <div className="stat-val">{stats?.blocked ?? '–'}</div>
                    <div className="stat-lbl">Tersumbat</div>
                  </div>
                  <div className="stat-item yellow-bg">
                    <div className="stat-val">{stats?.partial ?? '–'}</div>
                    <div className="stat-lbl">Sebagian</div>
                  </div>
                  <div className="stat-item green-bg">
                    <div className="stat-val">{stats?.clear ?? '–'}</div>
                    <div className="stat-lbl">Bersih</div>
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <div className="card-title">📐 Skor Risiko per Kelurahan</div>
            <div className="formula-box">
              <div><strong>Prioritas kasus</strong> = bobot keparahan × faktor konfirmasi × faktor rawan banjir</div>
              <div className="formula-sub">
                Bobot keparahan (dari AI): bersih 0 · sebagian 1 · tersumbat 2 · sangat tersumbat 3 ·
                Faktor konfirmasi: 1 + log₂(jumlah laporan kasus yang sama) ·
                Faktor rawan banjir: ×1.5 untuk {summary?.formula?.jumlah_kelurahan_rawan ?? '–'} kelurahan rawan banjir/rob (data BPBD DKI)
              </div>
              <div><strong>Skor kelurahan</strong> = min(100, 10 × jumlah prioritas kasus yang belum ditangani) · Rendah &lt; 25 · Sedang 25–49 · Tinggi 50–74 · Kritis ≥ 75</div>
            </div>
            {!summary?.risk_scores?.length ? (
              <div className="empty-state-sm">Belum ada data: belum ada laporan warga di kelurahan mana pun.</div>
            ) : (
              <div className="table-scroll">
                <table className="queue-table">
                  <thead>
                    <tr><th>Kelurahan</th><th>Laporan aktif</th><th>Skor</th><th>Perhitungan</th></tr>
                  </thead>
                  <tbody>
                    {summary.risk_scores.slice(0, 10).map(a => (
                      <tr key={a.kelurahan_kode}>
                        <td>
                          {a.kelurahan}<div className="formula-sub">Kec. {a.kecamatan}{a.flood_prone && ` · rawan ${a.flood_prone_categories.join('/')}`}</div>
                        </td>
                        <td>{a.open_reports} / {a.total_reports}</td>
                        <td><span className="priority-badge" style={{ background: riskColor(a.risk_level), color: '#fff' }}>{fmtScore(a.risk_score)} · {LEVEL_LABEL[a.risk_level]}</span></td>
                        <td className="formula-cell">{a.explanation}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {summary && (
              <div className="formula-sub" style={{ marginTop: 8 }}>
                {summary.no_data_count} dari {summary.total_kelurahan} kelurahan: <strong>belum ada data</strong> (belum ada laporan warga, tidak diberi skor).
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-title">🔧 Antrian Maintenance (urut prioritas formula)</div>
            {!summary?.maintenance_queue?.length ? (
              <div className="empty-state-sm">✅ Tidak ada antrian maintenance saat ini</div>
            ) : (
              <div className="table-scroll">
                <table className="queue-table">
                  <thead>
                    <tr>
                      <th>Prioritas</th>
                      <th>Lokasi</th>
                      <th>Perhitungan</th>
                      <th>Tim</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {summary.maintenance_queue.map(q => (
                      <tr key={q.task_id}>
                        <td><span className="priority-badge" style={priorityStyle(priorityLabel(q.priority))}>{priorityLabel(q.priority)}</span></td>
                        <td>{q.location_detail}<div className="formula-sub">Kel. {q.kelurahan}</div></td>
                        <td className="formula-cell">{q.priority_explanation}</td>
                        <td>{q.assigned_team || 'Belum ditugaskan'}</td>
                        <td>
                          <span className={`status-badge status-${q.status}`}>
                            {q.status === 'handled' ? 'Ditangani' : 'Menunggu'}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

        </main>
      </div>
    </div>
  )
}
