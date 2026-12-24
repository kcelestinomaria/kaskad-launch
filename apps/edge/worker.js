// Passes /api requests from kaskad.cc to the API. Every other path is a static file and never reaches this code.
const MAX_BODY = 1024 * 1024
const fail = (status, detail) => Response.json({ detail }, { status, headers: { 'Cache-Control': 'no-store' } })

export default {
  async fetch(request, env) {
    const url = new URL(request.url)
    // Private work travels with its key, so it must never cross the network unencrypted.
    if (url.protocol !== 'https:' && url.hostname !== 'localhost' && url.hostname !== '127.0.0.1') return fail(403, 'Open this site over https.')
    if (!env.API_ORIGIN || !env.PROXY_SECRET) return fail(503, 'KASKAD’s server is not connected yet.')
    if (request.body) {
      const size = request.headers.get('Content-Length')
      if (size === null) return fail(411, 'This request must state its length.')
      if (Number(size) > MAX_BODY) return fail(413, 'That request is too large.')
    }

    const headers = new Headers(request.headers)
    headers.delete('Cookie')
    // Set here, never copied from the visitor, because the API trusts them.
    headers.set('X-Real-IP', request.headers.get('CF-Connecting-IP') ?? 'unknown')
    headers.set('X-Proxy-Secret', env.PROXY_SECRET)
    try {
      return await fetch(new URL(url.pathname + url.search, env.API_ORIGIN), { method: request.method, headers, body: request.body, redirect: 'manual' })
    } catch {
      return fail(502, 'KASKAD’s server did not answer. Try again in a moment.')
    }
  },
}
