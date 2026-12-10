
// The single place that talks HTTP to the FastAPI backend.
let accessToken: string | null = null

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  'http://localhost:8000/api'

export const getAccessToken = () => accessToken

export const setAccessToken = (t: string | null) => {
  accessToken = t
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code?: string
  ) {
    super(message)
  }
}

async function toError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json()
    if (body?.error) {
      return new ApiError(res.status, body.error.message, body.error.code)
    }
    if (typeof body?.detail === 'string') {
      return new ApiError(res.status, body.detail)
    }
  } catch {
    // Not JSON
  }

  return new ApiError(
    res.status,
    res.status >= 500
      ? 'The server had a problem. Please try again.'
      : 'Request failed.'
  )
}

type RefreshResponse<TUser = unknown> = {
  access_token: string
  user: TUser
}

// All refresh operations share this single promise.
let refreshing: Promise<RefreshResponse | null> | null = null

export function refreshSession<TUser = unknown>():
  Promise<RefreshResponse<TUser> | null> {

  if (!refreshing) {
    refreshing = fetch(`${API_BASE_URL}/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
    })
      .then(async (r) => {
        if (!r.ok) return null

        const data = await r.json() as RefreshResponse

        if (!data.access_token) return null

        setAccessToken(data.access_token)
        return data
      })
      .catch(() => null)
      .finally(() => {
        refreshing = null
      })
  }

  return refreshing as Promise<RefreshResponse<TUser> | null>
}

/** Refresh the access token for automatic API retries. */
export async function refreshAccessToken(): Promise<boolean> {
  const result = await refreshSession()
  return result !== null
}

export async function api<T = unknown>(
  path: string,
  init: RequestInit = {},
  retry = true
): Promise<T> {
  let res: Response

  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      credentials: 'include',
      headers: {
        ...(init.body ? { 'Content-Type': 'application/json' } : {}),
        ...(accessToken
          ? { Authorization: `Bearer ${accessToken}` }
          : {}),
        ...init.headers,
      },
    })
  } catch {
    throw new ApiError(
      0,
      'Cannot reach the OneHop server. Is the backend running?',
      'network'
    )
  }

  if (
    res.status === 401 &&
    retry &&
    !path.startsWith('/auth/') &&
    await refreshAccessToken()
  ) {
    return api<T>(path, init, false)
  }

  if (!res.ok) throw await toError(res)

  return (
    res.status === 204 ? undefined : await res.json()
  ) as T
}

export const json = (body: unknown) => JSON.stringify(body)
