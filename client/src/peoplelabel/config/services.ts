import { api } from '../../common/api.ts'
import type { LabelInput, LabelSummary, NextPerson } from './models.ts'

export const PersonLabelService = {
  next: (caseId: string) => api.get<{ item: NextPerson | null }>(`/cases/${caseId}/people-labels/next`),
  summary: (caseId: string) => api.get<LabelSummary>(`/cases/${caseId}/people-labels/summary`),
  record: (caseId: string, input: LabelInput) => api.post<LabelSummary>(`/cases/${caseId}/people-labels`, input),
}
