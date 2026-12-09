export class ApiError extends Error {
  expired: boolean

  constructor(message: string, expired = false) {
    super(message)
    this.expired = expired
  }
}

type Json = Record<string, any>

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const isForm = init.body instanceof FormData
  const res = await fetch(path, {
    credentials: "same-origin",
    ...init,
    headers: {
      ...(isForm ? {} : { "Content-Type": "application/json" }),
      ...init.headers,
    },
  })
  const data: Json = await res.json().catch(() => ({}))

  if (res.status === 401 && !data.expired) {
    window.location.assign("/login")
    throw new ApiError("面板未登录")
  }
  if (!res.ok || data.ok === false) {
    throw new ApiError(data.error || data.message || `HTTP ${res.status}`, Boolean(data.expired))
  }
  return data as T
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, {
      method: "POST",
      body: body instanceof FormData ? body : JSON.stringify(body ?? {}),
    }),
  del: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "DELETE", body: JSON.stringify(body ?? {}) }),
}

export async function panelSession(): Promise<boolean> {
  const res = await fetch("/api/panel-session", { credentials: "same-origin" })
  if (!res.ok) return false
  const data = await res.json().catch(() => ({}))
  return Boolean(data.authenticated)
}

export async function panelLogin(password: string): Promise<void> {
  const res = await fetch("/api/panel-login", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok || data.ok === false) {
    throw new ApiError(data.error || "面板密码错误")
  }
}

export async function panelLogout(): Promise<void> {
  await fetch("/api/logout", { method: "POST", credentials: "same-origin" })
}
