import { Upload } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { ApiError } from '../../common/api.ts'
import { useCameras, useCreateCamera, useUploadEvidence } from '../config/hooks.ts'

type Kind = 'statement' | 'image' | 'video'

const input = 'w-full rounded-md border border-line-strong bg-page px-3 py-2 text-sm'
const label = 'mb-1 block text-sm font-medium text-body'

// "2026-01-02T22:10" means 22:10 in the business time zone (+05:30).
const toInstant = (local: string) => `${local}:00+05:30`

export function UploadPanel({ caseId }: { caseId: string }) {
  const [kind, setKind] = useState<Kind>('statement')
  const [title, setTitle] = useState('')
  const [witness, setWitness] = useState('')
  const [text, setText] = useState('')
  const [scan, setScan] = useState(false) // a photo or scan of a paper statement, instead of typing
  const [recordedAt, setRecordedAt] = useState('')
  const [cameraId, setCameraId] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [fileKey, setFileKey] = useState(0)
  const [problem, setProblem] = useState('')
  const [done, setDone] = useState('')
  const cameras = useCameras(caseId)
  const upload = useUploadEvidence(caseId)

  const [addingCamera, setAddingCamera] = useState(false)
  const [cameraName, setCameraName] = useState('')
  const [cameraPlace, setCameraPlace] = useState('')
  const [cameraShift, setCameraShift] = useState('0')
  const createCamera = useCreateCamera(caseId)

  function reset() {
    setTitle('')
    setWitness('')
    setText('')
    setRecordedAt('')
    setFile(null)
    setFileKey((k) => k + 1)
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    setProblem('')
    setDone('')
    if (!title.trim()) return setProblem('Enter a title.')
    const form = new FormData()
    form.set('kind', kind)
    form.set('title', title.trim())
    if (kind === 'statement') {
      if (!witness.trim()) return setProblem("Give a witness label like 'Witness 1'. Never a real name.")
      form.set('witness_label', witness.trim())
      if (scan) {
        if (!file) return setProblem('Choose a photo or scan (JPG or PNG) of the paper.')
        form.set('file', file)
      } else {
        if (!text.trim()) return setProblem('Type the statement.')
        form.set('text', text)
      }
    } else {
      if (!file) return setProblem(kind === 'image' ? 'Choose a JPG or PNG picture.' : 'Choose a video file.')
      form.set('file', file)
      if (recordedAt) form.set('recorded_at', toInstant(recordedAt))
      if (kind === 'video') {
        if (!cameraId) return setProblem('Choose the camera this video came from, or add one.')
        form.set('camera_id', cameraId)
      } else if (cameraId) form.set('camera_id', cameraId)
    }
    upload.mutate(form, {
      onSuccess: () => {
        setDone('Saved. It is being read now.')
        reset()
      },
      onError: (error) => setProblem(error instanceof ApiError ? error.message : 'Upload failed.'),
    })
  }

  function saveCamera() {
    if (!cameraName.trim()) return
    createCamera.mutate(
      {
        name: cameraName.trim(),
        place: cameraPlace.trim(),
        clock_correction_seconds: Number.parseInt(cameraShift, 10) || 0,
      },
      {
        onSuccess: (camera) => {
          setCameraId(camera.id)
          setAddingCamera(false)
          setCameraName('')
          setCameraPlace('')
          setCameraShift('0')
        },
      },
    )
  }

  const needsFile = kind !== 'statement'

  return (
    <form onSubmit={submit} className="rounded-xl border border-line bg-panel p-5">
      <h2 className="mb-4 flex items-center gap-2 text-base font-semibold">
        <Upload className="size-4 text-brand-400" aria-hidden /> Add evidence
      </h2>
      <div className="mb-4 flex gap-1 rounded-lg bg-raised p-1 text-sm">
        {(['statement', 'image', 'video'] as Kind[]).map((k) => (
          <button
            key={k}
            type="button"
            onClick={() => {
              setKind(k)
              setProblem('')
              setDone('')
              setFile(null)
              setFileKey((n) => n + 1)
            }}
            className={`flex-1 rounded-md px-3 py-1.5 font-medium ${
              kind === k ? 'bg-panel text-ink shadow-sm' : 'text-body hover:text-ink'
            }`}
          >
            {k === 'statement' ? 'Statement' : k === 'image' ? 'Picture' : 'Video'}
          </button>
        ))}
      </div>

      <div className="space-y-3">
        <div>
          <label htmlFor="title" className={label}>Title</label>
          <input id="title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={150} className={input} />
        </div>

        {kind === 'statement' && (
          <>
            <div>
              <label htmlFor="witness" className={label}>Witness label</label>
              <input id="witness" value={witness} onChange={(e) => setWitness(e.target.value)} placeholder="Witness 1" maxLength={60} className={input} />
              <p className="mt-1 text-xs text-muted">Use a label, never a real name.</p>
            </div>
            <div className="flex gap-1 rounded-lg bg-raised p-1 text-sm">
              {[false, true].map((photo) => (
                <button
                  key={String(photo)}
                  type="button"
                  onClick={() => {
                    setScan(photo)
                    setProblem('')
                    setFile(null)
                    setFileKey((n) => n + 1)
                  }}
                  className={`flex-1 rounded-md px-3 py-1.5 font-medium ${
                    scan === photo ? 'bg-panel text-ink shadow-sm' : 'text-body hover:text-ink'
                  }`}
                >
                  {photo ? 'Photo or scan' : 'Type it'}
                </button>
              ))}
            </div>
            {scan ? (
              <div>
                <label htmlFor="scan" className={label}>Photo or scan of the paper (JPG or PNG)</label>
                <input
                  key={fileKey}
                  id="scan"
                  type="file"
                  accept="image/jpeg,image/png"
                  onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                  className="block w-full text-sm text-body file:mr-3 file:rounded-md file:border-0 file:bg-raised file:px-3 file:py-2 file:text-sm file:font-medium file:text-brand-300"
                />
                <p className="mt-1 text-xs text-muted">
                  The computer reads the words from the picture. Printed or typed pages read well; handwriting may not.
                  You check the words against the paper.
                </p>
              </div>
            ) : (
              <div>
                <label htmlFor="text" className={label}>Statement</label>
                <textarea id="text" value={text} onChange={(e) => setText(e.target.value)} rows={6} className={input} />
              </div>
            )}
          </>
        )}

        {needsFile && (
          <>
            <div>
              <label htmlFor="file" className={label}>{kind === 'image' ? 'Picture (JPG or PNG)' : 'Video file'}</label>
              <input
                key={fileKey}
                id="file"
                type="file"
                accept={kind === 'image' ? 'image/jpeg,image/png' : 'video/*,.mkv'}
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                className="block w-full text-sm text-body file:mr-3 file:rounded-md file:border-0 file:bg-raised file:px-3 file:py-2 file:text-sm file:font-medium file:text-brand-300"
              />
            </div>
            <div>
              <label htmlFor="recorded" className={label}>When the recording started</label>
              <input id="recorded" type="datetime-local" value={recordedAt} onChange={(e) => setRecordedAt(e.target.value)} className={input} />
              {kind === 'video' && !recordedAt && (
                <p className="mt-1 text-xs text-amber-300">Without a time, this video is searchable but left out of the timeline.</p>
              )}
            </div>
            <div>
              <label htmlFor="camera" className={label}>Camera{kind === 'image' ? ' (optional)' : ''}</label>
              <div className="flex gap-2">
                <select id="camera" value={cameraId} onChange={(e) => setCameraId(e.target.value)} className={input}>
                  <option value="">Choose…</option>
                  {cameras.data?.map((c) => (
                    <option key={c.id} value={c.id}>{c.name}{c.place ? ` (${c.place})` : ''}</option>
                  ))}
                </select>
                <button type="button" onClick={() => setAddingCamera((v) => !v)} className="shrink-0 rounded-md border border-line-strong px-3 text-sm font-medium text-body hover:bg-raised">
                  New camera
                </button>
              </div>
            </div>
            {addingCamera && (
              <div className="space-y-2 rounded-lg bg-page p-3">
                <input aria-label="Camera name" placeholder="Camera name" value={cameraName} onChange={(e) => setCameraName(e.target.value)} className={input} />
                <input aria-label="Camera place" placeholder="Where it is" value={cameraPlace} onChange={(e) => setCameraPlace(e.target.value)} className={input} />
                <div>
                  <label htmlFor="shift" className="mb-1 block text-xs text-body">Clock correction in seconds (the camera clock is this far behind the real time; 0 if right)</label>
                  <input id="shift" type="number" value={cameraShift} onChange={(e) => setCameraShift(e.target.value)} className={input} />
                </div>
                <button type="button" onClick={saveCamera} disabled={createCamera.isPending} className="rounded-md bg-brand-600 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-60">
                  Save camera
                </button>
                {createCamera.error && <p className="text-sm text-red-300">{createCamera.error.message}</p>}
              </div>
            )}
          </>
        )}
      </div>

      {problem && <p role="alert" className="mt-4 rounded-md bg-red-950 px-3 py-2 text-sm text-red-200">{problem}</p>}
      {done && <p role="status" className="mt-4 rounded-md bg-emerald-950 px-3 py-2 text-sm text-emerald-300">{done}</p>}
      <button type="submit" disabled={upload.isPending} className="mt-4 w-full rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60">
        {upload.isPending ? 'Uploading…' : 'Add to case'}
      </button>
    </form>
  )
}
