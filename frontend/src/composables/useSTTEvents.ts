import { onMounted, onUnmounted, ref } from 'vue'

import { isSTTEvent, type STTEvent } from '../types/ws'
import type { WSConnectionStatus } from '../services/ws'
import { createWSClient } from '../services/ws'

const WS_BASE_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8080'

interface STTEventOptions {
  autoConnect?: boolean
}

export function useSTTEvents(options: STTEventOptions = {}) {
  const autoConnect = options.autoConnect ?? true
  const connectionStatus = ref<WSConnectionStatus>('disconnected')
  const isSpeaking = ref(false)
  const lastTranscription = ref<string | null>(null)
  /** Words recognized so far in the utterance being spoken; '' between utterances. */
  const partialText = ref('')
  /** Microphone loudness, 0 to 1, updated about 10 times a second while capturing. */
  const audioLevel = ref(0)
  /** True while the backend holds the microphone because the app is speaking aloud. */
  const isCapturePaused = ref(false)
  const error = ref<string | null>(null)

  const handlers = new Map<string, Set<(event: STTEvent) => void>>()

  function on<T extends STTEvent['type']>(
    type: T,
    handler: (event: Extract<STTEvent, { type: T }>) => void,
  ) {
    if (!handlers.has(type)) {
      handlers.set(type, new Set())
    }
    handlers.get(type)!.add(handler as (event: STTEvent) => void)
    return () => handlers.get(type)?.delete(handler as (event: STTEvent) => void)
  }

  function handle(event: STTEvent) {
    switch (event.type) {
      case 'speech_started':
        isSpeaking.value = true
        break
      case 'transcription_partial':
        isSpeaking.value = true
        partialText.value = event.data.text
        break
      case 'transcription':
        isSpeaking.value = false
        partialText.value = ''
        lastTranscription.value = event.data.text
        break
      case 'audio_level':
        audioLevel.value = event.data.level
        break
      case 'capture_paused':
        isCapturePaused.value = true
        isSpeaking.value = false
        partialText.value = ''
        audioLevel.value = 0
        break
      case 'capture_resumed':
        isCapturePaused.value = false
        break
      case 'error':
        isSpeaking.value = false
        partialText.value = ''
        error.value = event.data.error
        break
    }
    handlers.get(event.type)?.forEach((fn) => fn(event))
  }

  const wsClient = createWSClient({
    url: WS_BASE_URL.replace('http://', 'ws://').replace('https://', 'wss://') + '/api/v1/ws/speech-to-text',
    onMessage: (data) => {
      if (!isSTTEvent(data)) {
        console.warn('Ignoring unknown speech-to-text message', data)
        return
      }
      handle(data)
    },
    onStatusChange: (status) => {
      connectionStatus.value = status
      if (status !== 'connected') {
        // Nothing heard while the stream is down: do not leave a stale meter or transcript.
        audioLevel.value = 0
        partialText.value = ''
        isSpeaking.value = false
      }
    },
  })

  function connect() {
    wsClient.enableReconnect(true)
    wsClient.connect()
  }

  function disconnect() {
    wsClient.enableReconnect(false)
    wsClient.disconnect()
    isCapturePaused.value = false
  }

  onMounted(() => {
    if (autoConnect) {
      connect()
    }
  })
  onUnmounted(() => disconnect())

  return {
    connectionStatus,
    isSpeaking,
    lastTranscription,
    partialText,
    audioLevel,
    isCapturePaused,
    error,
    on,
    connect,
    disconnect,
  }
}
