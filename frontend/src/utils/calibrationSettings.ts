/**
 * Calibration settings (persisted in backend config.json under `calibration`).
 * Sizes are expressed as a percentage of the screen height so they adapt to any display.
 */
/**
 * Per-point phases:
 * travel (glide to the point) → attract (animated flower, waiting for a fixation in the detection zone)
 * → stabilize (target shrinks, donut starts) → acquire (samples recorded, quality checked) → reward.
 */
export type CalibrationPhase = 'travel' | 'attract' | 'stabilize' | 'acquire' | 'reward'

export interface CalibrationSettings {
  /** Diameter of the animated attractor (flower), % of screen height */
  target_animated_diameter_pct: number
  /** Diameter of the stabilized (shrunk) target, % of screen height */
  target_fixation_diameter_pct: number
  /** Radius of the detection zone around the true target, % of screen height */
  detection_radius_pct: number
  /** Duration of the glide between two points (ms) */
  travel_duration_ms: number
  /** Minimum continuous time in the detection zone to consider a fixation (ms) */
  min_fixation_ms: number
  /** Stabilization time (target shrinking) before acquisition starts (ms) */
  stabilization_ms: number
  /** Acquisition window during which samples are recorded (ms) */
  acquisition_window_ms: number
  /** Tolerated radial dispersion around the window median, % of screen height */
  dispersion_tolerance_pct: number
  /** Minimum proportion of valid samples in the acquisition window (%) */
  min_valid_ratio_pct: number
  /** Change attractor animation after this much inattention (s) */
  inattention_change_s: number
  /** Offer to skip the point after this delay (s) */
  skip_offer_delay_s: number
  /** Duration of the reward animation (ms) */
  reward_duration_ms: number
  /** Number of random targets in an accuracy test */
  test_point_count: number
  /** Play a sound when a point is completed */
  reward_sound: boolean
  /** Show detection zone and raw gaze during calibration (caregiver/debug) */
  show_debug_overlay: boolean
}

export const DEFAULT_CALIBRATION_SETTINGS: CalibrationSettings = {
  target_animated_diameter_pct: 12,
  target_fixation_diameter_pct: 5,
  detection_radius_pct: 17,
  travel_duration_ms: 2000,
  min_fixation_ms: 400,
  stabilization_ms: 500,
  acquisition_window_ms: 1000,
  dispersion_tolerance_pct: 2.5,
  min_valid_ratio_pct: 75,
  inattention_change_s: 5,
  skip_offer_delay_s: 17,
  reward_duration_ms: 800,
  test_point_count: 5,
  reward_sound: true,
  show_debug_overlay: false,
}

export type NumericCalibrationKey = {
  [K in keyof CalibrationSettings]: CalibrationSettings[K] extends number ? K : never
}[keyof CalibrationSettings]

export type BooleanCalibrationKey = {
  [K in keyof CalibrationSettings]: CalibrationSettings[K] extends boolean ? K : never
}[keyof CalibrationSettings]

export interface CalibrationFieldSpec {
  key: NumericCalibrationKey
  unit: 'pctHeight' | 'ms' | 's' | 'pct' | 'count'
  min: number
  max: number
  step: number
}

/** Allowed ranges (kept in sync with backend/app/schemas/config.py CalibrationConfig). */
export const CALIBRATION_FIELDS: CalibrationFieldSpec[] = [
  { key: 'target_animated_diameter_pct', unit: 'pctHeight', min: 5, max: 30, step: 0.5 },
  { key: 'target_fixation_diameter_pct', unit: 'pctHeight', min: 1, max: 15, step: 0.5 },
  { key: 'detection_radius_pct', unit: 'pctHeight', min: 5, max: 50, step: 0.5 },
  { key: 'travel_duration_ms', unit: 'ms', min: 0, max: 5000, step: 100 },
  { key: 'min_fixation_ms', unit: 'ms', min: 100, max: 3000, step: 50 },
  { key: 'stabilization_ms', unit: 'ms', min: 0, max: 3000, step: 50 },
  { key: 'acquisition_window_ms', unit: 'ms', min: 300, max: 5000, step: 50 },
  { key: 'dispersion_tolerance_pct', unit: 'pctHeight', min: 0.5, max: 15, step: 0.5 },
  { key: 'min_valid_ratio_pct', unit: 'pct', min: 10, max: 100, step: 5 },
  { key: 'inattention_change_s', unit: 's', min: 1, max: 60, step: 0.5 },
  { key: 'skip_offer_delay_s', unit: 's', min: 3, max: 120, step: 1 },
  { key: 'reward_duration_ms', unit: 'ms', min: 200, max: 5000, step: 50 },
  { key: 'test_point_count', unit: 'count', min: 3, max: 15, step: 1 },
]

export const CALIBRATION_BOOLEAN_FIELDS: BooleanCalibrationKey[] = ['reward_sound', 'show_debug_overlay']

/** Merge a (possibly partial / legacy) object with defaults and clamp numeric values. */
export function normalizeCalibrationSettings(raw: unknown): CalibrationSettings {
  const src = (raw && typeof raw === 'object' ? raw : {}) as Partial<Record<keyof CalibrationSettings, unknown>>
  const result: CalibrationSettings = { ...DEFAULT_CALIBRATION_SETTINGS }
  for (const field of CALIBRATION_FIELDS) {
    const value = Number(src[field.key])
    if (Number.isFinite(value)) {
      result[field.key] = Math.min(field.max, Math.max(field.min, value))
    }
  }
  for (const key of CALIBRATION_BOOLEAN_FIELDS) {
    if (typeof src[key] === 'boolean') {
      result[key] = src[key] as boolean
    }
  }
  return result
}

/** Returns the first field whose value is out of range, or null. */
export function findInvalidCalibrationField(settings: CalibrationSettings): CalibrationFieldSpec | null {
  for (const field of CALIBRATION_FIELDS) {
    const value = settings[field.key]
    if (!Number.isFinite(value) || value < field.min || value > field.max) {
      return field
    }
  }
  return null
}
