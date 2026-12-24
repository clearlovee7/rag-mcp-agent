export type IngestMode = 'append' | 'replace'


export interface IngestResult {
  ok: boolean,
  filename?: string
  chunks: number,
  total: number
}

export interface StoreInfo {
  ok?: boolean
  total: number
  files: Record<string, number>
}

export interface ApiError {
  detail?: string
  error?: string
}