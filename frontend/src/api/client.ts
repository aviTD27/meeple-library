import type { GameDetail, GamePage, GamePatch, Loan } from './types'

const API_BASE: string = import.meta.env.VITE_API_BASE ?? '/api'

export class ApiError extends Error {
  status: number
  code: string
  fieldErrors: Record<string, string>

  constructor(status: number, code: string, message: string, fieldErrors: Record<string, string>) {
    super(message)
    this.status = status
    this.code = code
    this.fieldErrors = fieldErrors
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json' },
  })
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const fieldErrors: Record<string, string> = {}
    for (const err of body?.errors ?? []) {
      if (err.field) fieldErrors[err.field] = err.message
    }
    throw new ApiError(
      response.status,
      body?.code ?? 'error',
      body?.message ?? `Request failed (${response.status})`,
      fieldErrors,
    )
  }
  return body as T
}

export interface GameFilters {
  q?: string
  category?: string
  players?: number
  available?: boolean
  page?: number
  page_size?: number
}

export function listGames(filters: GameFilters): Promise<GamePage> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== '') params.set(key, String(value))
  }
  return request<GamePage>(`/games?${params}`)
}

export const getGame = (id: number) => request<GameDetail>(`/games/${id}`)

export const updateGame = (id: number, patch: GamePatch) =>
  request<GameDetail>(`/games/${id}`, { method: 'PATCH', body: JSON.stringify(patch) })

export const lendGame = (id: number, borrowerName: string, dueAt?: string) =>
  request<Loan>(`/games/${id}/loans`, {
    method: 'POST',
    body: JSON.stringify({ borrower_name: borrowerName, due_at: dueAt || undefined }),
  })

export const returnLoan = (loanId: number) =>
  request<Loan>(`/loans/${loanId}/return`, { method: 'POST' })