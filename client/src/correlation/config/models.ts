export type Strength = 'strong' | 'moderate' | 'weak'
export type Decision = 'relevant' | 'irrelevant' | 'needs_review'

export type Reason = {
  code: string
  kind: 'support' | 'conflict' | 'note'
  supports: boolean
  text: string
  weight: number
  pointer: { type: string; observation_id: string } | null
}

export type Link = {
  id: string
  observation_a_id: string | null
  observation_b_id: string | null
  evidence_a_id: string
  evidence_b_id: string
  strength: Strength
  score: number
  rank_score: number
  reasons: Reason[]
  labels: {
    a: { title: string; kind: string; text: string }
    b: { title: string; kind: 'video' | 'image'; summary: string; starts_at: string | null; ends_at: string | null }
  }
  model_version: string
  needs_review: boolean
  decision: Decision | null // null means it is still only a suggestion
  decided_by: string | null
  decided_at: string | null
  note: string
  decision_count: number
  created_at: string
}

// Links whose details agree on the same moment of one video or picture (worked out by the server).
export type Scene = {
  id: string
  evidence_a_id: string
  evidence_b_id: string
  link_ids: string[]
  detail_count: number
  together: number // the most details on ONE person or vehicle (one box in the video)
  thing_count: number
  score: number
  starts_at: string | null
  ends_at: string | null
}
