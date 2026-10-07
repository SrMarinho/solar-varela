import createClient, { type Middleware } from 'openapi-fetch'

import type { paths } from './schema'
import { parseMatchReport, parseViewUpdate } from './validation'
import type {
  Account,
  AccountHistory,
  AccountMetrics,
  ApiErrorBody,
  AuthSession,
  Catalog,
  ClientCommand,
  Credentials,
  MatchReport,
  NotebookData,
  SettingsPatch,
  ViewUpdate,
} from './types'

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly reason: string,
  ) {
    super(reason)
    this.name = 'ApiError'
  }

  get isAuth(): boolean {
    return this.status === 401
  }
}

const NETWORK_ERROR = new ApiError(0, 'NETWORK', 'Sem conexão com o servidor.')

type TokenProvider = () => string | null

let matchTokenProvider: TokenProvider = () => null
let accountTokenProvider: TokenProvider = () => null

export function setTokenProvider(provider: TokenProvider): void {
  matchTokenProvider = provider
}

export function setAccountTokenProvider(provider: TokenProvider): void {
  accountTokenProvider = provider
}

function authMiddleware(provider: TokenProvider): Middleware {
  return {
    onRequest({ request }) {
      const token = provider()
      if (token) request.headers.set('Authorization', `Bearer ${token}`)
      return request
    },
  }
}

const http = createClient<paths>({ baseUrl: import.meta.env.VITE_API_BASE ?? '' })
http.use(authMiddleware(() => matchTokenProvider()))
const accountHttp = createClient<paths>({
  baseUrl: import.meta.env.VITE_API_BASE ?? '',
  credentials: 'include',
})
accountHttp.use(authMiddleware(() => accountTokenProvider()))

function toError(status: number, body: unknown): ApiError {
  const err = body as Partial<ApiErrorBody> | undefined
  return new ApiError(status, err?.code ?? 'UNKNOWN', err?.reason ?? 'Erro inesperado.')
}

async function call<T>(promise: Promise<{ data?: T; error?: unknown; response: Response }>) {
  let result: { data?: T; error?: unknown; response: Response }
  try {
    result = await promise
  } catch {
    throw NETWORK_ERROR
  }
  if (result.error !== undefined || !result.response.ok) {
    throw toError(result.response.status, result.error)
  }
  return { data: result.data, status: result.response.status }
}

export const api = {
  async catalog(): Promise<Catalog> {
    const { data } = await call(http.GET('/api/catalog'))
    return data as Catalog
  },

  async createMatch(name: string, settings: SettingsPatch = {}): Promise<Credentials> {
    const { data } = await call(accountHttp.POST('/api/matches', { body: { name, settings } }))
    return data as Credentials
  },

  async joinMatch(code: string, name: string, spectator = false): Promise<Credentials> {
    const { data } = await call(
      accountHttp.POST('/api/matches/join', { body: { code, name, spectator } }),
    )
    return data as Credentials
  },

  /** Returns ``null`` when nothing changed since ``since`` (HTTP 204). */
  async view(matchId: string, since: number): Promise<ViewUpdate | null> {
    const { data, status } = await call(
      http.GET('/api/matches/{match_id}/view', {
        params: { path: { match_id: matchId }, query: { since } },
        parseAs: 'text',
      }),
    )
    if (status === 204 || !data) return null
    return parseViewUpdate(JSON.parse(data as string))
  },

  async command(
    matchId: string,
    command: ClientCommand,
    clientSeq: number,
    since: number,
    expectedVersion?: number,
  ): Promise<ViewUpdate | null> {
    const { data, status } = await call(
      http.POST('/api/matches/{match_id}/commands', {
        params: { path: { match_id: matchId }, query: { since } },
        body: { command, client_seq: clientSeq, expected_version: expectedVersion ?? null },
        parseAs: 'text',
      }),
    )
    if (status === 204 || !data) return null
    return parseViewUpdate(JSON.parse(data as string))
  },

  async notebook(matchId: string): Promise<NotebookData> {
    const { data } = await call(
      http.GET('/api/matches/{match_id}/notebook', { params: { path: { match_id: matchId } } }),
    )
    return data as NotebookData
  },

  async saveNotebook(matchId: string, notebook: NotebookData): Promise<NotebookData> {
    const { data } = await call(
      http.PUT('/api/matches/{match_id}/notebook', {
        params: { path: { match_id: matchId } },
        body: notebook,
      }),
    )
    return data as NotebookData
  },

  /** Available once the match is over (HTTP 409 before that). */
  async report(matchId: string): Promise<MatchReport> {
    const { data } = await call(
      http.GET('/api/matches/{match_id}/report', { params: { path: { match_id: matchId } } }),
    )
    return parseMatchReport(data)
  },
}

export const accountApi = {
  async register(email: string, username: string, password: string): Promise<AuthSession> {
    const { data } = await call(
      accountHttp.POST('/api/auth/register', { body: { email, username, password } }),
    )
    return data as AuthSession
  },

  async login(email: string, password: string): Promise<AuthSession> {
    const { data } = await call(accountHttp.POST('/api/auth/login', { body: { email, password } }))
    return data as AuthSession
  },

  async refresh(): Promise<AuthSession> {
    const { data } = await call(accountHttp.POST('/api/auth/refresh'))
    return data as AuthSession
  },

  async logout(): Promise<void> {
    await call(accountHttp.POST('/api/auth/logout'))
  },

  async me(): Promise<Account> {
    const { data } = await call(accountHttp.GET('/api/me'))
    return data as Account
  },

  async rename(username: string): Promise<Account> {
    const { data } = await call(accountHttp.PATCH('/api/me', { body: { username } }))
    return data as Account
  },

  async stats(): Promise<AccountMetrics> {
    const { data } = await call(accountHttp.GET('/api/me/stats'))
    return data as AccountMetrics
  },

  async history(before?: number, limit = 20): Promise<AccountHistory> {
    const { data } = await call(
      accountHttp.GET('/api/me/history', { params: { query: { before, limit } } }),
    )
    return data as AccountHistory
  },

  async verifyEmail(token: string): Promise<void> {
    await call(accountHttp.POST('/api/auth/verify-email', { body: { token } }))
  },

  async resendVerification(): Promise<void> {
    await call(accountHttp.POST('/api/auth/resend-verification'))
  },

  async forgotPassword(email: string): Promise<void> {
    await call(accountHttp.POST('/api/auth/forgot-password', { body: { email } }))
  },

  async resetPassword(token: string, password: string): Promise<void> {
    await call(accountHttp.POST('/api/auth/reset-password', { body: { token, password } }))
  },
}
