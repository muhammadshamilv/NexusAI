import { api } from '../../common/api.ts'
import type { CaseDetail, Member, CaseSummary, CreateCaseInput, UpdateCaseInput } from './models.ts'

export const CaseService = {
  list: (archived = false) => api.get<CaseSummary[]>(archived ? '/cases?archived=1' : '/cases'),
  get: (id: string) => api.get<CaseDetail>(`/cases/${id}`),
  create: (input: CreateCaseInput) => api.post<CaseDetail>('/cases', input),
  update: (id: string, input: UpdateCaseInput) => api.patch<CaseDetail>(`/cases/${id}`, input),
  archive: (id: string) => api.post<CaseDetail>(`/cases/${id}/archive`, {}),
  members: (id: string) => api.get<Member[]>(`/cases/${id}/members`),
  addMember: (id: string, body: { email: string; is_lead: boolean }) => api.post<Member>(`/cases/${id}/members`, body),
  removeMember: (id: string, userId: string) => api.delete<void>(`/cases/${id}/members/${userId}`),
  restore: (id: string) => api.post<CaseDetail>(`/cases/${id}/restore`, {}),
}
