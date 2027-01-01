import { api } from '../../common/api.ts'
import type { CurrentUser, RequestAccessInput, ResetInput, RoleRow, SignInInput, UserRow } from './models.ts'

export const AccountService = {
  me: () => api.get<CurrentUser>('/auth/me'),
  // The server sends the CSRF cookie first, then accepts the sign-in.
  signIn: async (input: SignInInput) => {
    await api.get('/auth/csrf')
    return api.post<CurrentUser>('/auth/sign-in', input)
  },
  signOut: () => api.post<void>('/auth/sign-out'),
  requestAccess: async (input: RequestAccessInput) => {
    await api.get('/auth/csrf')
    const { again: _again, ...body } = input
    return api.post<{ detail: string }>('/auth/request-access', body)
  },
  resetPassword: async (input: ResetInput) => {
    await api.get('/auth/csrf')
    return api.post<void>('/auth/reset-password', { email: input.email, code: input.code, new_password: input.password })
  },
}

export const UserService = {
  list: () => api.get<UserRow[]>('/users'),
  roles: () => api.get<RoleRow[]>('/roles'),
  approve: (id: string, roleId: string) => api.post<UserRow>(`/users/${id}/approve`, { role_id: roleId }),
  reject: (id: string) => api.post<UserRow>(`/users/${id}/reject`),
  update: (id: string, body: { role_id?: string; status?: 'active' | 'disabled' }) => api.patch<UserRow>(`/users/${id}`, body),
  resetCode: (id: string) => api.post<{ code: string; minutes: number }>(`/users/${id}/reset-code`),
}
