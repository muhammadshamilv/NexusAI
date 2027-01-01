import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError } from '../../common/api.ts'
import type { CurrentUser } from './models.ts'
import { AccountService, UserService } from './services.ts'
import { accountKeys } from './utils.ts'

// null means "not signed in". Any other failure is a real error.
export const useMe = () =>
  useQuery<CurrentUser | null>({
    queryKey: accountKeys.me,
    queryFn: async () => {
      try {
        return await AccountService.me()
      } catch (error) {
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) return null
        throw error
      }
    },
  })

export const useSignIn = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: AccountService.signIn,
    onSuccess: (user) => {
      queryClient.clear()
      queryClient.setQueryData(accountKeys.me, user)
    },
  })
}

export const useSignOut = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: AccountService.signOut,
    onSuccess: () => {
      queryClient.clear()
      queryClient.setQueryData(accountKeys.me, null)
    },
  })
}

export const useRequestAccess = () => useMutation({ mutationFn: AccountService.requestAccess })
export const useResetPassword = () => useMutation({ mutationFn: AccountService.resetPassword })

export const useUsers = () => useQuery({ queryKey: ['users'], queryFn: UserService.list })
export const useRoles = () => useQuery({ queryKey: ['roles'], queryFn: UserService.roles })

function useUserAction<T>(fn: (input: T) => Promise<unknown>) {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: fn, onSuccess: () => queryClient.invalidateQueries({ queryKey: ['users'] }) })
}
export const useApprove = () => useUserAction(({ id, roleId }: { id: string; roleId: string }) => UserService.approve(id, roleId))
export const useReject = () => useUserAction((id: string) => UserService.reject(id))
export const useUpdateUser = () =>
  useUserAction(({ id, ...body }: { id: string; role_id?: string; status?: 'active' | 'disabled' }) => UserService.update(id, body))
export const useResetCode = () => useMutation({ mutationFn: (id: string) => UserService.resetCode(id) })
