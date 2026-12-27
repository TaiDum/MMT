import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

const API = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')
const MEDIA = {
  image: { label: 'ảnh', accept: 'image/jpeg,image/png,image/webp', hint: 'JPG, PNG, WebP' },
  video: { label: 'video', accept: 'video/mp4,.mp4', hint: 'MP4 · 5–15 giây' },
}

async function waitForApi() {
  // Chỉ kiểm tra khi người dùng nhận diện. Render Free có thể cần khởi động lại.
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const response = await fetch(API + '/health', {
        cache: 'no-store', signal: AbortSignal.timeout(25000),
      })
      if (response.ok && (await response.json()).status === 'ok') return
    } catch {
      // Có thể đang khởi động hoặc kết nối tạm thời gián đoạn.
    }
    if (attempt < 2) await new Promise(resolve => setTimeout(resolve, 1500 * (attempt + 1)))
  }
  throw new Error('Máy chủ nhận diện chưa sẵn sàng. Vui lòng chờ một chút rồi thử lại.')
}

function MediaPanel({ title, src, placeholder, description, isVideo, onError }) {
  return (
    <section className="panel">
      <h2>{title}</h2>
      <div className="image-frame">
        {!src ? <p>{placeholder}</p> : isVideo
          ? <video key={src} src={src} controls playsInline preload="metadata" aria-label={description} onError={onError} />
          : <img src={src} alt={description} />}
      </div>
    </section>
  )
}

function useObjectUrl(blob) {
  const [url, setUrl] = useState('')
  useEffect(() => {
    const nextUrl = blob ? URL.createObjectURL(blob) : ''
    setUrl(nextUrl)
    return () => { if (nextUrl) URL.revokeObjectURL(nextUrl) }
  }, [blob])
  return url
}

function Detector({ mode, onModeChange }) {
  const [limits, setLimits] = useState({ image_mb: 10, video_mb: 25 })
  const [threshold, setThreshold] = useState(null)
  const confidence = threshold ?? limits.confidence ?? 0.25
  const config = { ...MEDIA[mode], limit: limits[mode + '_mb'] }
  useEffect(() => {
    const controller = new AbortController()
    fetch(API + '/api/config', { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error()
        return response.json()
      }).then(setLimits).catch(() => {})
    return () => controller.abort()
  }, [mode])
  const isVideo = mode === 'video'
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const preview = useObjectUrl(file)
  const videoUrl = useObjectUrl(result?.video)

  function selectFile(nextFile) {
    setResult(null)
    const issue = !nextFile.size ? `Tệp ${config.label} rỗng.` :
      nextFile.size > config.limit * 1024 * 1024 ? `Vui lòng chọn ${config.label} không quá ${config.limit} MiB.` :
      isVideo && !/\.mp4$/i.test(nextFile.name) ? 'Vui lòng chọn tệp .mp4.' : ''
    setError(issue)
    setFile(issue ? null : nextFile)
  }

  async function detect(event) {
    event.preventDefault()
    if (!file || busy) return
    setResult(null)
    setError('')
    setBusy('connect')
    const body = new FormData()
    body.append('file', file)
    try {
      await waitForApi()
      setBusy('detect')
      const started = performance.now()
      const response = await fetch(`${API}/api/detect/${mode}`, {
        method: 'POST', body, headers: { 'X-Confidence': String(confidence) },
      })
      if (!response.ok) {
        const failure = await response.json().catch(() => null)
        throw new Error(typeof failure?.detail === 'string' ? failure.detail :
          `API không trả kết quả hợp lệ (HTTP ${response.status}). Kiểm tra backend và thử lại.`)
      }
      const data = isVideo && response.headers.get('content-type')?.startsWith('video/mp4')
        ? { video: await response.blob(), ...JSON.parse(response.headers.get('X-Video-Summary') || '{}') }
        : !isVideo ? await response.json().catch(() => null) : null
      if (!data || (isVideo && !data.video.size)) throw new Error('API không trả kết quả đúng định dạng.')
      setResult({ ...data, elapsedMs: Math.round(performance.now() - started) })
    } catch (problem) {
      setError(problem instanceof TypeError
        ? 'Kết nối tới máy chủ nhận diện bị gián đoạn. Hãy thử lại sau một chút.'
        : problem.message)
    } finally {
      setBusy('')
    }
  }

  const counts = Object.entries(result?.counts || {}).sort((a, b) => b[1] - a[1])
  const displayLabel = label => result?.labels_vi?.[label] || label

  return (
    <>
      <div className="mode-picker" role="group" aria-label="Chế độ nhận diện">
        <button type="button" aria-pressed={!isVideo} disabled={Boolean(busy)} onClick={() => onModeChange('image')}>Ảnh</button>
        <button type="button" aria-pressed={isVideo} disabled={Boolean(busy)} onClick={() => onModeChange('video')}>Video MP4</button>
      </div>
      <form className="panel controls" onSubmit={detect}>
        <div className="file-details">
          <strong>{file?.name ?? `Chưa chọn ${config.label}`}</strong>
          <span>{file ? `${(file.size / 1024).toFixed(1)} KiB · ` : ''}{config.hint} · tối đa {config.limit} MiB</span>
        </div>
        <label className="confidence">
          <span>Ngưỡng tin cậy <strong>{Math.round(confidence * 100)}%</strong></span>
          <input type="range" min="0.01" max="1" step="0.01" value={confidence} disabled={Boolean(busy)}
            onChange={event => { setThreshold(Number(event.target.value)); setResult(null) }} />
        </label>
        <div className="actions">
          <label className={`button file-picker${busy ? ' disabled' : ''}`}>
            Chọn {config.label}
            <input aria-label={`Chọn ${config.label} từ máy`} type="file" accept={config.accept} disabled={Boolean(busy)}
              onChange={(event) => {
                const nextFile = event.target.files?.[0]
                if (nextFile) selectFile(nextFile)
                event.target.value = ''
              }} />
          </label>
          <button className="primary" disabled={!file || Boolean(busy)}>
            {busy === 'connect' ? 'Đang kết nối…' : busy === 'detect' ? 'Đang xử lý…' : 'Nhận diện'}
          </button>
        </div>
      </form>
      <p className="hint">Điểm tin cậy là dự đoán của mô hình. Ngưỡng thấp có thể tạo thêm khung sai, ngưỡng cao có thể bỏ sót đối tượng.</p>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="notice" role="status">
        {busy === 'connect' ? 'Đang kiểm tra máy chủ. Có thể phải chờ dịch vụ miễn phí khởi động.' : busy === 'detect' && isVideo
          ? 'YOLO đang xử lý video. Kết quả sẽ hiện khi xử lý xong.' : ''}
      </div>

      <div className="image-grid" aria-busy={Boolean(busy)}>
        <MediaPanel title={`01 · ${isVideo ? 'Video' : 'Ảnh'} đầu vào`} src={preview} placeholder="Tệp bạn chọn sẽ hiện ở đây."
          description="Tệp trước khi nhận diện" isVideo={isVideo} />
        <MediaPanel title="02 · Kết quả YOLO" src={isVideo ? videoUrl : result?.annotated_image}
          placeholder="Kết quả có khung và nhãn đối tượng sẽ hiện ở đây." description="Kết quả đã vẽ khung và nhãn đối tượng"
          isVideo={isVideo} onError={() => setError('Trình duyệt không phát được video kết quả. Bạn vẫn có thể tải MP4 xuống.')} />
      </div>
      {result && !isVideo && (
        <section className="panel stats" aria-label="Thống kê kết quả" aria-live="polite">
          <h2>{result.detections.length ? `Phát hiện ${result.detections.length} đối tượng` : 'Không phát hiện đối tượng'}</h2>
          <p>{counts.map(([label, total]) => `${displayLabel(label)}: ${total}`).join(' · ') || 'Không có kết quả vượt ngưỡng tin cậy.'}</p>
          {result.detections.length > 0 && <details open>
            <summary>Độ tin cậy và tọa độ từng khung</summary>
            <div className="table-wrap"><table>
              <thead><tr><th>Nhãn</th><th>Tin cậy</th><th>Khung (x₁, y₁, x₂, y₂)</th></tr></thead>
              <tbody>{result.detections.map((item, n) =>
                <tr key={n}><td>{item.label_vi || displayLabel(item.label)}</td><td>{(item.confidence * 100).toFixed(1)}%</td><td>{item.box.join(', ')}</td></tr>
              )}</tbody>
            </table></div>
          </details>}
          <p>YOLO: {result.inference_ms} ms · Trình duyệt gửi yêu cầu và đọc phản hồi: {result.elapsedMs} ms</p>
        </section>
      )}
      {videoUrl && (
        <section className="panel stats" aria-live="polite">
          <h2>Video kết quả đã sẵn sàng</h2>
          {result.frames && <>
            <p>YOLO xử lý {result.frames} khung · Tổng thời gian dự đoán {(result.inference_ms / 1000).toFixed(2)} giây · Ngưỡng {Math.round(result.threshold * 100)}%</p>
            {counts.length ? <div className="table-wrap"><table>
              <thead><tr><th>Nhãn</th><th>Lượt phát hiện</th><th>Nhiều nhất trong một khung</th></tr></thead>
              <tbody>{counts.map(([label, total]) =>
                <tr key={label}><td>{displayLabel(label)}</td><td>{total}</td><td>{result.peaks[label]}</td></tr>)}</tbody>
            </table></div> : <p>Không phát hiện đối tượng vượt ngưỡng.</p>}
            <p>Cùng một đối tượng có thể xuất hiện trong nhiều khung. Mỗi lần xuất hiện được tính một lượt.</p>
          </>}
          <p>Thời gian gửi, xử lý và tải kết quả: {(result.elapsedMs / 1000).toFixed(1)} giây.</p>
          <a className="button download" href={videoUrl} download="yolo-ket-qua.mp4">Tải MP4 kết quả</a>
        </section>
      )}
    </>
  )
}

function App() {
  const [mode, setMode] = useState('image')
  return (
    <main>
      <header>
        <p className="eyebrow">MINI PROJECT MẠNG MÁY TÍNH</p>
        <h1>Nguyễn Đức Tài 20233628</h1>
        <p>Gửi ảnh hoặc video ngắn để xem YOLO tìm thấy gì.</p>
      </header>
      <Detector key={mode} mode={mode} onModeChange={setMode} />
    </main>
  )
}

createRoot(document.getElementById('root')).render(<App />)
