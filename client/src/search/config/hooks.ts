import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { SearchService } from './services.ts'

export const useSearch = (caseId: string) =>
  useMutation({ mutationFn: (input: Parameters<typeof SearchService.run>[1]) => SearchService.run(caseId, input) })

export const useSearchFeedback = (caseId: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: Parameters<typeof SearchService.feedback>[1]) => SearchService.feedback(caseId, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['cases', caseId, 'search-kept'] }),
  })
}

export const useKeptResults = (caseId: string) =>
  useQuery({ queryKey: ['cases', caseId, 'search-kept'], queryFn: () => SearchService.kept(caseId) })

export const useSearchHelp = (caseId: string) =>
  useQuery({ queryKey: ['cases', caseId, 'search-help'], queryFn: () => SearchService.help(caseId) })
