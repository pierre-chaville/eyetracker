import { computed, onScopeDispose, readonly, ref, watch, type Ref } from 'vue'

import type { WSConnectionStatus } from '../services/ws'

/**
 * What the microphone is doing, for the caregiver:
 * - paused:     not capturing (session off, speech stream down, or the app speaking aloud)
 * - listening:  capturing, waiting for speech
 * - speech:     the caregiver is speaking: words are being recognized. Voice activity alone
 *               (Deepgram `speech_started`) does not count: it fires on any noise in the room.
 * - processing: transcribing / generating the next choices
 * - ready:      new choices just arrived (shown briefly, then back to listening)
 */
export type CaptureStatus = 'paused' | 'listening' | 'speech' | 'processing' | 'ready'
export type CapturePausedReason = 'off' | 'disconnected' | 'speaking_aloud'

/** Silence Deepgram waits for before finalizing an utterance (backend `ENDPOINTING_MS`). */
export const SILENCE_ENDPOINT_MS = 2000
/** Audio level (0–1, -60..0 dBFS) above which the caregiver is taken to be speaking. */
export const SPEECH_LEVEL = 0.35
/**
 * Speech without any new word for this long ends, even if no final sentence came (Deepgram
 * sends new interim words about every second while someone speaks).
 */
export const SPEECH_TIMEOUT_MS = SILENCE_ENDPOINT_MS + 500
/** How long "ready" stays shown once new choices arrive. */
export const READY_MS = 1500
const TICK_MS = 100

export interface CaptureStatusOptions {
  /** Communication session running (capture requested). */
  active: Readonly<Ref<boolean>>
  /** Speech-to-text event stream. */
  connection: Readonly<Ref<WSConnectionStatus>>
  /** Backend paused the microphone while the app speaks aloud. */
  capturePaused: Readonly<Ref<boolean>>
  /** Choices being generated. */
  processing: Readonly<Ref<boolean>>
  /** Microphone loudness, 0 to 1. */
  audioLevel: Readonly<Ref<number>>
  /** Clock in ms (tests inject one). */
  now?: () => number
}

export function useCaptureStatus(options: CaptureStatusOptions) {
  const now = options.now ?? (() => performance.now())
  const clock = ref(now())
  const speechActive = ref(false)
  const silenceStartedAt = ref<number | null>(null)
  const readyUntil = ref(0)
  let lastSpeechActivityAt = 0

  const pausedReason = computed<CapturePausedReason | null>(() => {
    if (!options.active.value) return 'off'
    if (options.connection.value !== 'connected') return 'disconnected'
    if (options.capturePaused.value) return 'speaking_aloud'
    return null
  })

  const status = computed<CaptureStatus>(() => {
    const reason = pausedReason.value
    if (reason === 'off' || reason === 'disconnected') return 'paused'
    if (options.processing.value) return 'processing'
    if (reason === 'speaking_aloud') return 'paused'
    if (speechActive.value) return 'speech'
    if (clock.value < readyUntil.value) return 'ready'
    return 'listening'
  })

  /**
   * Share of the silence window left before the utterance ends (1 → 0), while the caregiver
   * is quiet in the middle of speech; null when no countdown runs.
   */
  const silenceRemaining = computed<number | null>(() => {
    if (status.value !== 'speech' || silenceStartedAt.value === null) return null
    const elapsed = clock.value - silenceStartedAt.value
    return Math.min(1, Math.max(0, 1 - elapsed / SILENCE_ENDPOINT_MS))
  })

  function endSpeech(): void {
    speechActive.value = false
    silenceStartedAt.value = null
  }

  /** New words recognized (call it with the text: empty text is ignored). */
  function speechActivity(words = 'words'): void {
    if (pausedReason.value !== null || words.trim() === '') return
    const t = now()
    clock.value = t
    lastSpeechActivityAt = t
    speechActive.value = true
    silenceStartedAt.value = null
  }

  /** The utterance was finalized (or failed): capture of this sentence is over. */
  function speechEnded(): void {
    endSpeech()
  }

  /** New choices are on screen. */
  function choicesReady(): void {
    const t = now()
    clock.value = t
    readyUntil.value = t + READY_MS
  }

  function tick(): void {
    const t = now()
    clock.value = t
    if (!speechActive.value) return
    if (pausedReason.value !== null || t - lastSpeechActivityAt > SPEECH_TIMEOUT_MS) {
      endSpeech()
      return
    }
    if (options.audioLevel.value >= SPEECH_LEVEL) {
      silenceStartedAt.value = null
    } else if (silenceStartedAt.value === null) {
      silenceStartedAt.value = t
    }
  }

  watch(pausedReason, (reason) => {
    if (reason !== null) endSpeech()
    if (reason === 'off') readyUntil.value = 0
  })

  const timer = setInterval(tick, TICK_MS)
  onScopeDispose(() => clearInterval(timer))

  return {
    status,
    pausedReason,
    silenceRemaining,
    speechActive: readonly(speechActive),
    speechActivity,
    speechEnded,
    choicesReady,
    /** Advance the clock now (the interval does it every 100 ms). */
    tick,
  }
}
