import { Account } from '@kaskad/shared-types'
import { z } from 'zod'
import { ApiError, get, savedWorkspaceKey, send } from './api'

export const accountQuery = { queryKey: ['account'], queryFn: () => get(Account, '/account'), staleTime: 5 * 60_000 }

const Proof = z.object({ token: z.string() })
const SAID: Record<string, string> = {
  INVALID_OTP: 'That code is not right. Check it and try again.', OTP_EXPIRED: 'That code has expired. Ask for a new one.', TOO_MANY_ATTEMPTS: 'Too many wrong tries. Ask for a new code.',
}

/** Codes come straight from the sign-in service, so its limits apply to each visitor and not to all of them together. */
async function ask(authUrl: string, path: string, body: object): Promise<unknown> {
  let res: Response
  try {
    res = await fetch(`${authUrl}${path}`, { method: 'POST', credentials: 'omit', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  } catch {
    throw new ApiError(0, 'The sign-in service did not answer. Try again in a moment.')
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, res.status === 429 ? 'Too many codes were asked for. Wait a minute, then try again.' : SAID[data?.code] ?? 'Signing in did not work. Try again in a moment.')
  return data
}

export const sendCode = (authUrl: string, email: string) => ask(authUrl, '/email-otp/send-verification-otp', { email, type: 'sign-in' })

/** Trades the code for a proof, and the proof for Kaskad's own cookie. Work already made in this browser comes along. */
export async function enterCode(authUrl: string, email: string, otp: string) {
  const { token } = Proof.parse(await ask(authUrl, '/sign-in/email-otp', { email, otp }))
  const key = savedWorkspaceKey()
  return send(z.object({ email: z.string(), moved: z.number() }), 'POST', '/account/session', { token }, key ? { 'X-Workspace-Key': key } : undefined)
}
