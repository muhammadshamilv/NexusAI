import { useMutation } from '@tanstack/react-query'
import { SearchService } from './services.ts'

export const useSearch = (caseId: string) =>
  useMutation({ mutationFn: (input: Parameters<typeof SearchService.run>[1]) => SearchService.run(caseId, input) })

export const useSearchFeedback = (caseId: string) =>
  useMutation({ mutationFn: (input: Parameters<typeof SearchService.feedback>[1]) => SearchService.feedback(caseId, input) })
