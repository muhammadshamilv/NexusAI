export type EvidenceKind = 'statement' | 'image' | 'video'
export type EvidenceStatus = 'queued' | 'processing' | 'ready' | 'failed'

// What a statement says about when and where (read by fixed rules, not guessed).
export type StatementTime = {
  text: string
  start: number
  end: number
  from: string
  to: string
  approximate: boolean
  assumed_date: boolean
  assumed_half_day: boolean
}
export type StatementPlace = { text: string; start: number; end: number }
export type Facts = { times?: StatementTime[]; places?: StatementPlace[] }

export type Evidence = {
  id: string
  kind: string
  title: string
  status: EvidenceStatus
  status_message: string
  size_bytes: number
  sha256: string
  recorded_at: string | null
  witness_label: string
  camera_id: string | null
  has_file: boolean
  duration_seconds: number | null
  video_width: number | null
  video_height: number | null
  playable: boolean
  withdrawn: boolean
  created_at: string
  facts: Facts
}

export type EvidenceDetail = Evidence & {
  original_name: string
  text: string
  withdrawn_at: string | null
  withdraw_reason: string
}

export type Camera = {
  id: string
  name: string
  place: string
  clock_correction_seconds: number
}

export type Attribute = { value: string; confidence: number }

export type Observation = {
  id: string
  evidence_id: string
  source: 'video' | 'image' | 'text'
  object_class: string
  attributes: Record<string, Attribute>
  confidence: number
  // A picture: pixel box. A video: boxes over time. A statement: null (see text_start/text_end).
  box: {
    x1?: number
    y1?: number
    x2?: number
    y2?: number
    width: number
    height: number
    samples?: number[][] // [seconds, x1, y1, x2, y2]
    video_start?: number
    video_end?: number
  } | null
  text_start: number | null
  text_end: number | null
  is_negated: boolean
  is_uncertain: boolean
  parent_id: string | null
  starts_at: string | null
  ends_at: string | null
}

// What a person may change about evidence. The file itself is never changed.
export type EvidenceChanges = { title?: string; witness_label?: string; recorded_at?: string; camera_id?: string | null }
