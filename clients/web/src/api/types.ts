import type { components } from './schema'

type S = components['schemas']

export type PlayerView = S['PlayerView']
export type ViewUpdate = S['ViewUpdate']
export type EventView = S['EventView']
export type Affordances = S['AffordancesView']
export type BoardPosition = S['BoardPosition']
export type ReachableTarget = S['ReachableTarget']
export type PublicPlayer = S['PublicPlayerView']
export type Me = S['MeView']
export type TurnView = S['TurnView']
export type RefutationView = S['RefutationView']
export type OutcomeView = S['OutcomeView']
export type Solution = S['SolutionView']
export type SettingsView = S['SettingsView']
export type SettingsPatch = S['SettingsPatch']
export type Credentials = S['CredentialsOut']
export type Catalog = S['CatalogOut']
export type NotebookData = S['NotebookData']
export type CellMark = S['CellMark']
export type ApiErrorBody = S['ErrorOut']
export type MatchReport = S['MatchReport']
export type PlayerReport = S['PlayerReport']
export type AbilityInfo = S['AbilityOut']
export type AbilityOption = S['AbilityOptionView']
export type AbilityTarget = S['AbilityTargetIn']
export type AbilityTargetKind =
  | 'none'
  | 'player'
  | 'player_card'
  | 'card'
  | 'suspect'
  | 'weapon'
  | 'room'
  | 'value'
  | 'trio'
  | 'ability'

export type ClientCommand = S['CommandEnvelope']['command']
export type CommandType = ClientCommand['type']

export type CardKind = 'suspect' | 'weapon' | 'room'
export type Mark = CellMark['mark']

export type TurnState =
  | 'escolhendo_movimento'
  | 'movendo'
  | 'no_comodo'
  | 'no_corredor'
  | 'aguardando_refutacao'
  | 'pos_palpite'
  | 'acusando'

export type MatchPhase = 'lobby' | 'em_andamento' | 'finalizada' | 'encerrada'
export interface Account {
  id: string
  email: string
  username: string
  email_verified: boolean
}

export interface AuthSession {
  account: Account
  access_token: string
  access_expires_at: number
}

export interface AccountMetrics {
  matches: number
  wins: number
  win_rate: number
  turns: number
  suggestions: number
  unrefuted: number
  cards_received: number
  cards_shown: number
  squares_walked: number
  timeouts: number
  accusations_right: number
  accusations_wrong: number
  duration_seconds: number
  avg_duration_seconds: number
  avg_turns: number
}

export interface HistoryItem {
  result_id: string
  match_id: string
  mode: string
  ranked: boolean
  finished_at: number
  duration_seconds: number
  reason: string
  username: string
  suspect_id: string | null
  winner: boolean
  bot_took_over: boolean
  metrics: Record<string, unknown>
}

export interface AccountHistory {
  items: HistoryItem[]
  next_cursor: number | null
}
