export type SimilarCase = {
  id: string
  score: number
  shared: string[]
  parts: { name: string; points: number }[]
  member: boolean
  reference?: string
  title?: string
  lead?: { name: string; email: string }[]
}
export type SimilarCases = { cases: SimilarCase[]; others: number; model_version: string; label: string }
