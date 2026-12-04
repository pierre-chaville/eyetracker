import { computed, ref } from 'vue'

import { configAPI } from '../services/api'
import { isDwellFeedback, type DwellFeedback } from '../utils/dwellCell'

interface EyeTrackingConfig {
  dwell_time?: number
  dwell_feedback?: string
  dwell_grace_ms?: number
  dwell_start_delay_ms?: number
  selection_cooldown_ms?: number
  selection_sound?: boolean
  capture_sound?: boolean
  show_gaze_cursor?: boolean
}

/**
 * Settings of the gaze-selectable grids (Communicate, Keyboard), from Setup > Eye tracking.
 * Defaults match the backend's `EyeTrackingConfig`; `load()` fetches the saved values.
 */
export function useGridSettings() {
  const dwellTime = ref(2.0) // seconds
  const dwellMs = computed(() => dwellTime.value * 1000)
  const dwellGraceMs = ref(250)
  const selectionCooldownMs = ref(750)
  const dwellStartDelayMs = ref(300)
  const dwellFeedback = ref<DwellFeedback>('fill_bottom')
  const selectionSound = ref(true)
  const captureSound = ref(true)
  /** Hidden by default (she may chase it); key G toggles it during a session. */
  const showGazeCursor = ref(false)

  function apply(et: EyeTrackingConfig): void {
    if (et.dwell_time) dwellTime.value = et.dwell_time
    if (isDwellFeedback(et.dwell_feedback)) dwellFeedback.value = et.dwell_feedback
    if (typeof et.dwell_grace_ms === 'number') dwellGraceMs.value = et.dwell_grace_ms
    if (typeof et.dwell_start_delay_ms === 'number') dwellStartDelayMs.value = et.dwell_start_delay_ms
    if (typeof et.selection_cooldown_ms === 'number') selectionCooldownMs.value = et.selection_cooldown_ms
    if (typeof et.selection_sound === 'boolean') selectionSound.value = et.selection_sound
    if (typeof et.capture_sound === 'boolean') captureSound.value = et.capture_sound
    if (typeof et.show_gaze_cursor === 'boolean') showGazeCursor.value = et.show_gaze_cursor
  }

  async function load(): Promise<void> {
    try {
      const data = (await configAPI.get()) as { eye_tracking?: EyeTrackingConfig }
      apply(data.eye_tracking ?? {})
    } catch (err) {
      console.error('Error loading grid settings, using defaults:', err)
    }
  }

  return {
    dwellTime,
    dwellMs,
    dwellGraceMs,
    selectionCooldownMs,
    dwellStartDelayMs,
    dwellFeedback,
    selectionSound,
    captureSound,
    showGazeCursor,
    apply,
    load,
  }
}
