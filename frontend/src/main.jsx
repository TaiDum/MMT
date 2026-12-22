import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

const MEDIA = {
  image: { label: 'ảnh', accept: 'image/jpeg,image/png,image/webp', limit: 10, hint: 'JPG, PNG, WebP · tối đa 10 MiB', sample: 'bus.jpg' },
  video: { label: 'video', accept: 'video/mp4,.mp4', limit: 25, hint: 'MP4 · 5–15 giây · tối đa 25 MiB', sample: 'bus-demo.mp4' },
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
  const config = MEDIA[mode]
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

  async function selectSample() {
    setBusy('sample')
    setError('')
    try {
      const response = await fetch(`${import.meta.env.BASE_URL}${config.sample}`)
      if (!response.ok) throw new Error()
      const blob = await response.blob()
      selectFile(new File([blob], config.sample, { type: blob.type }))
    } catch {
      setError(`Không tải được ${config.label} mẫu. Bạn có thể chọn tệp từ máy.`)
    } finally {
      setBusy('')
    }
  }

  async function detect(event) {
    event.preventDefault()
    if (!file || busy) return
    setResult(null)
    setError('')
    setBusy('detect')
    const body = new FormData()
    body.append('file', file)
    const started = performance.now()
    try {
      const response = await fetch(`/api/detect/${mode}`, { method: 'POST', body })
      if (!response.ok) {
        const failure = await response.json().catch(() => null)
        throw new Error(typeof failure?.detail === 'string' ? failure.detail :
          `API không trả kết quả hợp lệ (HTTP ${response.status}). Kiểm tra backend và thử lại.`)
      }
      const data = isVideo && response.headers.get('content-type')?.startsWith('video/mp4')
        ? { video: await response.blob() }
        : !isVideo ? await response.json().catch(() => null) : null
      if (!data || (isVideo && !data.video.size)) throw new Error('API không trả kết quả đúng định dạng.')
      setResult({ ...data, elapsedMs: Math.round(performance.now() - started) })
    } catch (problem) {
      setError(problem instanceof TypeError ? 'Không kết nối được API. Kiểm tra backend và thử lại.' : problem.message)
    } finally {
      setBusy('')
    }
  }

  const counts = result?.detections?.reduce((totals, { label }) => {
    totals.set(label, (totals.get(label) ?? 0) + 1)
    return totals
  }, new Map())

  return (
    <>
      <div className="mode-picker" role="group" aria-label="Chế độ nhận diện">
        <button type="button" aria-pressed={!isVideo} disabled={Boolean(busy)} onClick={() => onModeChange('image')}>Ảnh</button>
        <button type="button" aria-pressed={isVideo} disabled={Boolean(busy)} onClick={() => onModeChange('video')}>Video MP4</button>
      </div>
      <form className="panel controls" onSubmit={detect}>
        <div className="file-details">
          <strong>{file?.name ?? `Chưa chọn ${config.label}`}</strong>
          <span>{file ? `${(file.size / 1024).toFixed(1)} KiB · ` : ''}{config.hint}</span>
        </div>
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
          <button type="button" onClick={selectSample} disabled={Boolean(busy)}>Thử {config.label} mẫu</button>
          <button className="primary" disabled={!file || Boolean(busy)}>{busy === 'detect' ? 'Đang xử lý…' : 'Nhận diện'}</button>
        </div>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="notice" role="status">
        {busy === 'sample' ? `Đang tải ${config.label} mẫu…` : busy === 'detect' && isVideo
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
          <p>{[...counts].map(([label, total]) => `${label}: ${total}`).join(' · ') || 'Không có kết quả vượt ngưỡng tin cậy.'}</p>
          <p>YOLO: {result.inference_ms} ms · Trình duyệt gửi yêu cầu và đọc phản hồi: {result.elapsedMs} ms</p>
        </section>
      )}
      {videoUrl && (
        <section className="panel stats" aria-live="polite">
          <h2>Video kết quả đã sẵn sàng</h2>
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
        <h1>YOLO Lab</h1>
        <p>Gửi ảnh hoặc video ngắn để xem YOLO tìm thấy gì.</p>
      </header>
      <Detector key={mode} mode={mode} onModeChange={setMode} />
    </main>
  )
}

createRoot(document.getElementById('root')).render(<App />)
