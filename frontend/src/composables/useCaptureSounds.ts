import { watch, type Ref } from 'vue'

import type { CaptureStatus } from './useCaptureStatus'
import { playCaptureEndSound, playCaptureStartSound } from '../utils/calibrationSound'

/** A short tone when the capture of a sentence starts, a different one when it ends. */
export function useCaptureSounds(status: Readonly<Ref<CaptureStatus>>, enabled: Readonly<Ref<boolean>>): void {
  watch(status, (current, previous) => {
    if (!enabled.value) return
    if (current === 'speech' && previous !== 'speech') {
      playCaptureStartSound()
    } else if (previous === 'speech' && current !== 'paused') {
      playCaptureEndSound()
    }
  })
}
