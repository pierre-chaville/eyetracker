export interface STTConnectedEvent {
  type: 'connected'
  data: { message: string }
  timestamp: string
}

export interface STTSpeechStartedEvent {
  type: 'speech_started'
  data: Record<string, never>
  timestamp: string
}

/** Words recognized so far in the current utterance (replaced by each new one). */
export interface STTPartialTranscriptionEvent {
  type: 'transcription_partial'
  data: { text: string }
  timestamp: string
}

/** Microphone loudness, about 10 times a second: 0 (silence) to 1 (full scale). */
export interface STTAudioLevelEvent {
  type: 'audio_level'
  data: { level: number }
  timestamp: string
}

/** Capture paused while the app speaks aloud (TTS), then resumed. */
export interface STTCaptureEvent {
  type: 'capture_paused' | 'capture_resumed'
  data: Record<string, never>
  timestamp: string
}

export interface STTTranscriptionEvent {
  type: 'transcription'
  data: { text: string }
  timestamp: string
}

export interface STTErrorEvent {
  type: 'error'
  data: { error: string }
  timestamp: string
}

export interface STTPongEvent {
  type: 'pong'
  data: string
}

export type STTEvent =
  | STTConnectedEvent
  | STTSpeechStartedEvent
  | STTPartialTranscriptionEvent
  | STTTranscriptionEvent
  | STTAudioLevelEvent
  | STTCaptureEvent
  | STTErrorEvent
  | STTPongEvent

export const STT_EVENT_TYPES: ReadonlySet<STTEvent['type']> = new Set([
  'connected',
  'pong',
  'speech_started',
  'transcription_partial',
  'transcription',
  'audio_level',
  'capture_paused',
  'capture_resumed',
  'error',
])

/** Envelope check before dispatch: unknown or malformed messages are dropped. */
export function isSTTEvent(value: unknown): value is STTEvent {
  if (typeof value !== 'object' || value === null) return false
  const { type } = value as { type?: unknown }
  return typeof type === 'string' && STT_EVENT_TYPES.has(type as STTEvent['type'])
}
