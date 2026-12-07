export type Category = 'strategy' | 'family' | 'party' | 'cooperative' | 'card'
export const CATEGORIES: Category[] = ['strategy', 'family', 'party', 'cooperative', 'card']

export interface Loan {
  id: number
  game_id: number
  borrower_name: string
  borrowed_at: string
  due_at: string
  returned_at: string | null
  overdue: boolean
}

export interface Game {
  id: number
  sku: string
  title: string
  category: Category
  min_players: number
  max_players: number
  playtime_minutes: number
  min_age: number
  copies_owned: number
  copies_available: number
  created_at: string
  updated_at: string
}

export interface GameDetail extends Game {
  active_loans: Loan[]
}

export interface GamePage {
  items: Game[]
  total: number
  page: number
  page_size: number
}

export const EDITABLE = [
  'title', 'category', 'min_players', 'max_players', 'playtime_minutes', 'min_age', 'copies_owned',
] as const
export type EditableKey = (typeof EDITABLE)[number]
export type GameForm = Pick<Game, EditableKey>
export type GamePatch = Partial<GameForm>