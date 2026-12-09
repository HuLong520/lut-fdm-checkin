export function formatTs(ts?: number | null): string {
  if (!ts) return "—"
  return new Date(ts * 1000).toLocaleString("zh-CN", { hour12: false })
}

export function formatTime(value?: string | null): string {
  if (!value) return "—"
  const match = value.match(/(\d{2}:\d{2})/)
  return match ? match[1] : value
}

export function formatWindow(begin?: string, end?: string): string {
  return `${formatTime(begin)} - ${formatTime(end)}`
}

export function monthNow(): string {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`
}

export function isExpired(ts?: number | null): boolean {
  return Boolean(ts && ts * 1000 < Date.now())
}
