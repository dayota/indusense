export interface ProcessingLog {
  id: number
  created_at: string
  stage: 'bronze' | 'silver' | 'gold'
  execution_id: string
  operation: 'ingestion' | 'analysis'
  message: string
  status: string
  level: 'info' | 'success' | 'error'
}
export interface ProcessingLogPage { items: ProcessingLog[]; cursor: number; has_more: boolean }
export type ProcessingLogConnection = 'idle' | 'connecting' | 'connected' | 'retrying'
