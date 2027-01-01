import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { UpdateCaseInput } from './models.ts'
import { CaseService } from './services.ts'
import { caseKeys } from './utils.ts'

export const useCases = (archived = false) =>
  useQuery({ queryKey: [...caseKeys.all, { archived }], queryFn: () => CaseService.list(archived) })

export const useCase = (id: string) =>
  useQuery({ queryKey: caseKeys.detail(id), queryFn: () => CaseService.get(id) })

export const useCreateCase = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: CaseService.create,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: caseKeys.all }),
  })
}

export const useUpdateCase = (id: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: UpdateCaseInput) => CaseService.update(id, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: caseKeys.all }),
  })
}

// Archive hides a case from the main list. Restore brings it back. Nothing is ever deleted.
export const useArchiveCase = (id: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => CaseService.archive(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: caseKeys.all }),
  })
}

export const useRestoreCase = (id: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => CaseService.restore(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: caseKeys.all }),
  })
}

export const useMembers = (caseId: string) =>
  useQuery({ queryKey: ['members', caseId], queryFn: () => CaseService.members(caseId) })

export const useAddMember = (caseId: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (body: { email: string; is_lead: boolean }) => CaseService.addMember(caseId, body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['members', caseId] }),
  })
}

export const useRemoveMember = (caseId: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (userId: string) => CaseService.removeMember(caseId, userId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['members', caseId] }),
  })
}
