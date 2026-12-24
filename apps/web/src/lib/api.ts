import type { z } from 'zod'

const KEY = 'kaskad.workspace'

/** A random key made in this browser. It is the only way to reach this workspace, and the server stores just its hash. */
export function workspaceKey(): string {
  let key = localStorage.getItem(KEY)
  if (!key) {
    const bytes = crypto.getRandomValues(new Uint8Array(32))
    key = btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
    localStorage.setItem(KEY, key)
  }
  return key
}

/** The key if this browser already has one, without making one. */
export const savedWorkspaceKey = () => localStorage.getItem(KEY)

export class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message) }
}

export async function request(path: string, init: RequestInit = {}): Promise<Response> {
  let res: Response
  try {
    res = await fetch(`/api${path}`, {
      ...init, headers: { ...(init.body ? { 'Content-Type': 'application/json' } : {}), ...(/^\/(investigations|reports)/.test(path) ? { 'X-Workspace-Key': workspaceKey() } : {}), ...init.headers },
    })
  } catch {
    throw new ApiError(0, 'KASKAD’s server did not answer. Check that it is running, then try again.')
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new ApiError(res.status, typeof body?.detail === 'string' ? body.detail : res.status >= 500 ? 'Something failed on the server. Try again in a moment.' : 'That request was not accepted.')
  }
  return res
}

export async function get<T extends z.ZodType>(schema: T, path: string): Promise<z.infer<T>> {
  return schema.parse(await (await request(path)).json())
}

export async function send<T extends z.ZodType>(schema: T, method: string, path: string, body?: unknown, headers?: Record<string, string>): Promise<z.infer<T>> {
  return schema.parse(await (await request(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })).json())
}

export function query(params: Record<string, string | number | boolean | string[] | null | undefined>): string {
  const q = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (Array.isArray(v)) v.forEach((x) => q.append(k, x))
    else if (v !== null && v !== undefined && v !== '' && v !== false) q.set(k, String(v))
  }
  const s = q.toString()
  return s ? `?${s}` : ''
}

export function download(name: string, content: BlobPart, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }))
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
