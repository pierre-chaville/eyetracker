import type { CalibrationCoefficients } from './tracking'

export interface MessageResponse {
  success: boolean
  message: string
}

export interface SpeechToTextStatusResponse {
  is_active: boolean
  websocket_connections: number
}

export interface UserRead {
  id: number
  name: string
  calibration?: string | { affine_coefficients?: CalibrationCoefficients }
  [key: string]: unknown
}

export interface CaregiverRead {
  id: number
  name: string
  [key: string]: unknown
}

export interface Choice {
  id: string
  text?: string
  icon?: string
  probability?: number
  pictogram_url?: string
}

export interface ChoicesResponse {
  choices: Choice[]
}

export interface KeyboardLayoutRead {
  id: number
  name: string
  description?: string | null
  rows: number
  columns: number
  predictive_cells: number
  sort_order: number
  cells?: string[][] | null
  created_at: string
  updated_at: string
}

/** Calibration history (see backend/app/services/calibration_metrics.py for definitions) */
export interface CalibrationMetrics {
  points_total: number
  points_completed: number
  stability_median_px?: number | null
  stability_median_pct?: number | null
  fit_residual_median_px?: number | null
  fit_residual_median_pct?: number | null
  accuracy_median_px?: number | null
  accuracy_median_pct?: number | null
  accuracy_max_px?: number | null
  accuracy_max_pct?: number | null
  time_to_fixation_median_ms?: number | null
  time_to_fixation_trend_ms?: number | null
  time_to_complete_median_ms?: number | null
}

export interface CalibrationPointRecord {
  position: { label?: string; x?: number; y?: number }
  targetX: number
  targetY: number
  samples: Array<{ x: number; y: number; screenX?: number; screenY?: number; timestamp?: number }>
  skipped: boolean
  time_to_fixation_ms?: number | null
  time_to_complete_ms?: number | null
  attempts?: number | null
  result?: Record<string, number> | null
}

export interface CalibrationTestRead {
  id: number
  calibration_id: number
  user_id: number
  created_at?: string | null
  screen_width?: number | null
  screen_height?: number | null
  metrics?: CalibrationMetrics | null
  settings?: Record<string, unknown> | null
  points?: CalibrationPointRecord[] | null
}

export interface CalibrationSummary {
  id: number
  user_id: number
  created_at?: string | null
  is_active: boolean
  source: 'procedure' | 'legacy' | string
  screen_width?: number | null
  screen_height?: number | null
  metrics?: CalibrationMetrics | null
  affine_coefficients?: CalibrationCoefficients | null
  tests_count: number
  last_test?: CalibrationTestRead | null
}

export interface CalibrationDetail extends CalibrationSummary {
  settings?: Record<string, unknown> | null
  points?: CalibrationPointRecord[] | null
  tests: CalibrationTestRead[]
}

/** OpenRouter text-to-speech model (GET /tts/models) */
export interface TTSModel {
  id: string
  name: string
  voices: string[]
}

export interface TTSPreviewRequest {
  text: string
  model?: string
  voice?: string
  speed?: number
  provider?: string
}
