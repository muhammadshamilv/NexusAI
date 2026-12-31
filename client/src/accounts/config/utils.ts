export const accountKeys = {
  me: ['me'] as const,
}

export function can(permissions: string[] | undefined, permission: string): boolean {
  return permissions?.includes(permission) ?? false
}
