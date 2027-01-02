import { api } from '../../common/api.ts'
import type { FeedbackInput, KeptResult, SearchAnswer, SearchHelp, SearchInput } from './models.ts'

export const SearchService = {
  feedback: (caseId: string, { searchId, ...body }: FeedbackInput) => api.post<{ id: string }>(`/cases/${caseId}/search/${searchId}/feedback`, body),
  help: (caseId: string) => api.get<SearchHelp>(`/cases/${caseId}/search-help`),
  kept: (caseId: string) => api.get<KeptResult[]>(`/cases/${caseId}/search-kept`),
  run: (caseId: string, input: SearchInput) => api.post<SearchAnswer>(`/cases/${caseId}/search`, input),
}
