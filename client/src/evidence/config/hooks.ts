import { useEffect, useRef } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { EvidenceChanges } from './models.ts'
import { EvidenceService } from './services.ts'
import { evidenceKeys, isBusy } from './utils.ts'

export const useEvidenceList = (caseId: string) =>
  useQuery({
    queryKey: evidenceKeys.list(caseId),
    queryFn: () => EvidenceService.list(caseId),
    // While anything is being read, check again every 3 seconds. Then stop.
    refetchInterval: (query) => (isBusy(query.state.data) ? 3000 : false),
  })

export const useEvidenceDetail = (caseId: string, id: string | null) =>
  useQuery({
    queryKey: [...evidenceKeys.list(caseId), id],
    queryFn: () => EvidenceService.get(caseId, id as string),
    enabled: id !== null,
  })

export const useCameras = (caseId: string) =>
  useQuery({ queryKey: evidenceKeys.cameras(caseId), queryFn: () => EvidenceService.cameras(caseId) })

export function useObservations(caseId: string, busy: boolean) {
  const queryClient = useQueryClient()
  const wasBusy = useRef(false)
  // The moment the last item finishes, read what was found once more. Without this the page can keep
  // an answer fetched a second too early, and show a finished video with no boxes until a reload.
  useEffect(() => {
    if (wasBusy.current && !busy) void queryClient.invalidateQueries({ queryKey: evidenceKeys.observations(caseId) })
    wasBusy.current = busy
  }, [busy, caseId, queryClient])
  return useQuery({
    queryKey: evidenceKeys.observations(caseId),
    queryFn: () => EvidenceService.observations(caseId),
    refetchInterval: busy ? 3000 : false,
  })
}

function useRefresh(caseId: string) {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: ['cases', caseId] })
}

export const useUploadEvidence = (caseId: string) => {
  const refresh = useRefresh(caseId)
  return useMutation({ mutationFn: (form: FormData) => EvidenceService.upload(caseId, form), onSuccess: refresh })
}

export const useWithdrawEvidence = (caseId: string) => {
  const refresh = useRefresh(caseId)
  return useMutation({
    mutationFn: (v: { id: string; reason: string }) => EvidenceService.withdraw(caseId, v.id, v.reason),
    onSuccess: refresh,
  })
}

export const useRetryEvidence = (caseId: string) => {
  const refresh = useRefresh(caseId)
  return useMutation({ mutationFn: (id: string) => EvidenceService.retry(caseId, id), onSuccess: refresh })
}

export const useEditEvidence = (caseId: string) => {
  const refresh = useRefresh(caseId)
  return useMutation({
    mutationFn: (v: { id: string; changes: EvidenceChanges }) => EvidenceService.edit(caseId, v.id, v.changes),
    onSuccess: refresh,
  })
}

export const useCreateCamera = (caseId: string) => {
  const refresh = useRefresh(caseId)
  return useMutation({
    mutationFn: (input: { name: string; place: string; clock_correction_seconds: number }) =>
      EvidenceService.createCamera(caseId, input),
    onSuccess: refresh,
  })
}
