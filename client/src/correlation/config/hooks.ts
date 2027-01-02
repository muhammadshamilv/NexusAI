import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { Decision } from './models.ts'
import { LinkService } from './services.ts'
import { linkKeys } from './utils.ts'

export const useLinks = (caseId: string) =>
  useQuery({ queryKey: linkKeys.list(caseId), queryFn: () => LinkService.list(caseId) })

// One decision for several links at once: accepting or rejecting a whole scene.
export const useReviewLinks = (caseId: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ linkIds, decision }: { linkIds: string[]; decision: Decision }) => {
      for (const linkId of linkIds) await LinkService.review(caseId, linkId, decision)
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: linkKeys.list(caseId) })
      queryClient.invalidateQueries({ queryKey: ['graph', caseId] })
    },
  })
}

export const useScenes = (caseId: string) =>
  useQuery({ queryKey: linkKeys.scenes(caseId), queryFn: () => LinkService.scenes(caseId) })

export const useRefreshLinks = (caseId: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => LinkService.refresh(caseId),
    onSuccess: (links) => {
      queryClient.setQueryData(linkKeys.list(caseId), links)
      queryClient.invalidateQueries({ queryKey: linkKeys.scenes(caseId) })
    },
  })
}

export const useReviewLink = (caseId: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ linkId, decision }: { linkId: string; decision: Decision }) =>
      LinkService.review(caseId, linkId, decision),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: linkKeys.list(caseId) })
      queryClient.invalidateQueries({ queryKey: ['graph', caseId] })
    },
  })
}
