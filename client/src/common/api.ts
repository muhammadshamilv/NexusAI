// The one place that talks to the server. Services call `api`, screens never call fetch.

export class ApiError extends Error {
  status: number
  fields: Record<string, string[]>

  constructor(status: number, message: string, fields: Record<string, string[]> = {}) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

// Read fresh each time: the server changes the token when someone signs in.
function csrfToken(): string {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : ''
}

function sentence(status: number, data: unknown): { message: string; fields: Record<string, string[]> } {
  const fields: Record<string, string[]> = {}
  if (data && typeof data === 'object') {
    const body = data as Record<string, unknown>
    if (typeof body.detail === 'string') return { message: body.detail, fields }
    for (const [name, value] of Object.entries(body)) {
      if (Array.isArray(value)) fields[name] = value.map(String)
    }
    const first = Object.entries(fields)[0]
    if (first) {
      const [name, messages] = first
      const label = name === 'non_field_errors' ? '' : `${name.replaceAll('_', ' ')}: `
      return { message: `${label}${messages[0]}`, fields }
    }
  }
  if (status >= 500) return { message: 'Something went wrong on the server. Try again.', fields }
  return { message: 'That did not work. Try again.', fields }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const isForm = body instanceof FormData // a file upload: the browser sets the content type itself
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json'
  if (method !== 'GET') headers['X-CSRFToken'] = csrfToken()

  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      credentials: 'same-origin',
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check that it is running.')
  }

  if (response.status === 204) return undefined as T
  const data: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const { message, fields } = sentence(response.status, data)
    throw new ApiError(response.status, message, fields)
  }
  return data as T
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body ?? {}),
  patch: <T>(path: string, body: unknown) => request<T>('PATCH', path, body),
  postForm: <T>(path: string, form: FormData) => request<T>('POST', path, form),
  delete: <T>(path: string) => request<T>('DELETE', path),
}
