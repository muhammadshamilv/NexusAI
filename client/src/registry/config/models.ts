export type FileState = 'ok' | 'changed' | 'missing' | 'no_file' | 'not_registered'

export type Score = { label: string; value: string }

export type VersionRow = {
  id: number
  version: string
  file: string
  hash: string
  scores: Score[]
  card: string
  active: boolean
  registered_at: string
}

export type ModelRow = {
  model: string
  code: string
  name: string
  job: string
  state: FileState
  needs_reprocess: boolean
  active: VersionRow | null
  older: VersionRow[]
}

export type ModelVersions = {
  models: ModelRow[]
  trace: { observations: number; traced: number }
}
