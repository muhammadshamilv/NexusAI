import type { Reason, Strength } from '../../correlation/config/models.ts'

export type SearchResult = {
  observation_id: string
  evidence_id: string
  evidence: { id: string; title: string; kind: 'video' | 'image' }
  starts_at: string | null
  ends_at: string | null
  summary: string
  strength: Strength
  score: number
  reasons: Reason[]
}

// Two things of one sentence (a person and a car) found at the same moment of the same video or picture.
export type CombinedResult = {
  strength: Strength // the weaker of the two
  score: number
  evidence_id: string
  evidence: { id: string; title: string; kind: 'video' | 'image' }
  starts_at: string | null
  ends_at: string | null
  parts: SearchResult[]
}

export type SearchAnswer = {
  understood: string | null
  unread: string[]
  notice: string | null
  results: SearchResult[]
  combined: CombinedResult[]
  message: string | null
  search_id: string | null
}

export type SearchInput = { query: string; kind: 'video' | 'image' | null }

export type FeedbackDecision = 'relevant' | 'irrelevant' | 'needs_review'
export type FeedbackInput = { searchId: string; observation_id: string; decision: FeedbackDecision; note: string }

export type SearchHelp = {
  buttons: { query: string }[]
  summary: { group: string; items: { label: string; count: number; query: string }[]; unreadable: number }[]
  not_seen: { query: string; said_by: string }[]
}

export type KeptResult = {
  id: string
  observation_id: string
  query: string
  summary: string
  evidence: { title: string; kind: 'video' | 'image' }
  starts_at: string | null
  ends_at: string | null
  strength: import('../../correlation/config/models.ts').Strength
  reasons: import('../../correlation/config/models.ts').Reason[]
  decided_by: string
  decided_at: string
  note: string
}
