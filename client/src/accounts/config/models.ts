import { z } from 'zod'

export type CurrentUser = {
  id: string
  email: string
  name: string
  role: string | null
  permissions: string[]
}

// Quick messages while typing. The server's check is the one that decides.
export const signInSchema = z.object({
  email: z.string().trim().min(1, 'Enter your email address.').email('That is not an email address.'),
  password: z.string().min(1, 'Enter your password.'),
})

export type SignInInput = z.infer<typeof signInSchema>

export type UserRow = {
  id: string
  email: string
  name: string
  organisation: string
  requested_role: string
  role_id: string | null
  role: string | null
  status: 'active' | 'disabled' | 'pending' | 'rejected'
  created_at: string
}

export type RoleRow = { id: string; name: string; permissions: string[] }

const password = z.string().min(10, 'Use at least 10 characters.').max(256)

export const requestAccessSchema = z
  .object({
    name: z.string().trim().min(1, 'Enter your name.').max(150),
    email: z.string().trim().min(1, 'Enter your email address.').email('That is not an email address.'),
    organisation: z.string().trim().max(150),
    requested_role: z.enum(['Lead Investigator', 'Investigator', 'Viewer']),
    password,
    again: z.string(),
  })
  .refine((v) => v.password === v.again, { path: ['again'], message: 'The two passwords are different.' })
export type RequestAccessInput = z.infer<typeof requestAccessSchema>

export const resetSchema = z
  .object({
    email: z.string().trim().min(1, 'Enter your email address.').email('That is not an email address.'),
    code: z.string().trim().min(1, 'Enter the code the administrator gave you.'),
    password,
    again: z.string(),
  })
  .refine((v) => v.password === v.again, { path: ['again'], message: 'The two passwords are different.' })
export type ResetInput = z.infer<typeof resetSchema>
