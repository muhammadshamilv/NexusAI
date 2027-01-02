import { api } from '../../common/api.ts'
import type { Camera, EvidenceChanges, Evidence, EvidenceDetail, Observation } from './models.ts'

export const EvidenceService = {
  list: (caseId: string) => api.get<Evidence[]>(`/cases/${caseId}/evidence`),
  get: (caseId: string, id: string) => api.get<EvidenceDetail>(`/cases/${caseId}/evidence/${id}`),
  upload: (caseId: string, form: FormData) => api.postForm<EvidenceDetail>(`/cases/${caseId}/evidence`, form),
  withdraw: (caseId: string, id: string, reason: string) =>
    api.post<EvidenceDetail>(`/cases/${caseId}/evidence/${id}/withdraw`, { reason }),
  retry: (caseId: string, id: string) => api.post<EvidenceDetail>(`/cases/${caseId}/evidence/${id}/retry`),
  edit: (caseId: string, id: string, changes: EvidenceChanges) =>
    api.post<Evidence>(`/cases/${caseId}/evidence/${id}/edit`, changes),
  cameras: (caseId: string) => api.get<Camera[]>(`/cases/${caseId}/cameras`),
  createCamera: (caseId: string, input: { name: string; place: string; clock_correction_seconds: number }) =>
    api.post<Camera>(`/cases/${caseId}/cameras`, input),
  observations: (caseId: string) => api.get<Observation[]>(`/cases/${caseId}/observations`),
}
