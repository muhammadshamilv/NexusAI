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

export type SearchAnswer = {
  understood: string | null
  unread: string[]
  notice: string | null
  results: SearchResult[]
  message: string | null
  search_id: string | null
}

export type SearchInput = { query: string; kind: 'video' | 'image' | null }

export type FeedbackDecision = 'relevant' | 'irrelevant' | 'needs_review'
export type FeedbackInput = { searchId: string; observation_id: string; decision: FeedbackDecision; note: string }
