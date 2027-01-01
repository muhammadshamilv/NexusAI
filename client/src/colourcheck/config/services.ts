import { api } from '../../common/api.ts'
import type { CheckSummary, NextItem, Part, Verdict } from './models.ts'

export const ColourCheckService = {
  next: (caseId: string) => api.get<{ item: NextItem | null }>(`/cases/${caseId}/colour-checks/next`),
  summary: (caseId: string) => api.get<CheckSummary>(`/cases/${caseId}/colour-checks/summary`),
  record: (caseId: string, input: { observation_id: string; part: Part; verdict: Verdict; correct_value?: string }) =>
    api.post<CheckSummary>(`/cases/${caseId}/colour-checks`, input),
}
