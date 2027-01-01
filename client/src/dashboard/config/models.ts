import type { Decision, Strength } from '../../correlation/config/models.ts'

export type Dashboard = {
  evidence: {
    total: number
    by_kind: { kind: string; count: number }[]
    by_status: { status: string; count: number }[]
  }
  links: {
    possible: number
    waiting: number
    accepted: number
    rejected: number
    strongest: { id: string; strength: Strength; decision: Decision | null; said: string; seen: string; seen_title: string }[]
  }
  seen: {
    people: number
    vehicles: number
    bags: number
    timeline_tracks: number
    first_seen: string | null
    last_seen: string | null
  }
  problems: { evidence_id: string; title: string; message: string }[]
}

export type CaseRow = { id: string; reference: string; title: string; status: string; evidence: number; waiting: number; accepted: number; failed: number }
export type HomeDashboard = { cases: number; open: number; evidence: number; waiting: number; accepted: number; failed: number; by_case: CaseRow[] }
