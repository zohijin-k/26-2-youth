/** Read Retry-After without rendering arbitrary header text. */
export function parseRetryAfter(header: string | null, now = Date.now()): number | null {
  if (header === null || header.length > 128) return null
  const value = header.trim()
  if (/^\d+$/.test(value)) {
    const seconds = Number(value)
    return Number.isSafeInteger(seconds) ? seconds : null
  }
  if (!/^[A-Za-z]{3}, .+ GMT$/.test(value)) return null
  const date = Date.parse(value)
  return Number.isFinite(date) ? Math.max(0, Math.ceil((date - now) / 1000)) : null
}
