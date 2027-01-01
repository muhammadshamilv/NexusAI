import { api } from '../../common/api.ts'
import type { CaseDetail, CaseSummary, CreateCaseInput, UpdateCaseInput } from './models.ts'

export const CaseService = {
  list: (archived = false) => api.get<CaseSummary[]>(archived ? '/cases?archived=1' : '/cases'),
  get: (id: string) => api.get<CaseDetail>(`/cases/${id}`),
  create: (input: CreateCaseInput) => api.post<CaseDetail>('/cases', input),
  update: (id: string, input: UpdateCaseInput) => api.patch<CaseDetail>(`/cases/${id}`, input),
  archive: (id: string) => api.post<CaseDetail>(`/cases/${id}/archive`, {}),
  restore: (id: string) => api.post<CaseDetail>(`/cases/${id}/restore`, {}),
}
