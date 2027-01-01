import { api } from '../../common/api.ts'
import type { SimilarCases } from './models.ts'

export const SimilarityService = {
  get: (caseId: string) => api.get<SimilarCases>(`/cases/${caseId}/similar`),
}
