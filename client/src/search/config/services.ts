import { api } from '../../common/api.ts'
import type { FeedbackInput, SearchAnswer, SearchInput } from './models.ts'

export const SearchService = {
  feedback: (caseId: string, { searchId, ...body }: FeedbackInput) => api.post<{ id: string }>(`/cases/${caseId}/search/${searchId}/feedback`, body),
  run: (caseId: string, input: SearchInput) => api.post<SearchAnswer>(`/cases/${caseId}/search`, input),
}
