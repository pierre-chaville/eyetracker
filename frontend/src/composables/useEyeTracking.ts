import { ref, type Ref } from 'vue'

import { createWSClient, type WSConnectionStatus } from '../services/ws'
import { applyAffineTransformation } from '../utils/calibration'
import type { CalibrationCoefficients, GazePoint, TrackingData } from '../types/tracking'

/**
 * Reconnection to the Tobii bridge: 1 s, 2 s, 4 s, 8 s, then every 10 s, without giving up
 * (the bridge may be started, or restarted, at any time).
 */
export const GAZE_RECONNECT = {
  reconnectIntervalMs: 1000,
  backoffFactor: 2,
  maxReconnectIntervalMs: 10_000,
  maxReconnectAttempts: Number.POSITIVE_INFINITY,
} as const

const CONNECTION_LOST_MESSAGE = 'Connection error. Make sure the C# app is running.'
const INVALID_URL_MESSAGE = 'Failed to connect. Check the WebSocket URL.'
const INVALID_MESSAGE = 'Invalid message format'

interface EyeTrackingOptions {
  wsUrl?: string
  autoConnect?: boolean
  onGazeUpdate?: (point: GazePoint) => void
  onTrackingDataUpdate?: (data: TrackingData) => void
  calibrationCoefficients?: CalibrationCoefficients | null
  isFullscreen?: boolean | Ref<boolean>
  initialIsFullscreen?: boolean
  skipCalibration?: boolean
}

interface EyeTrackingState {
  wsUrl: ReturnType<typeof ref<string>>
  isConnected: ReturnType<typeof ref<boolean>>
  /** Finer than isConnected: tells "reconnecting" apart from "disconnected". */
  connectionStatus: ReturnType<typeof ref<WSConnectionStatus>>
  gazePoint: ReturnType<typeof ref<GazePoint | null>>
  trackingData: ReturnType<typeof ref<TrackingData | null>>
  messageCount: ReturnType<typeof ref<number>>
  fps: ReturnType<typeof ref<number>>
  error: ReturnType<typeof ref<string | null>>
  windowOffset: ReturnType<typeof ref<{ x: number; y: number }>>
  manualOffset: ReturnType<typeof ref<{ x: number; y: number }>>
  invertY: ReturnType<typeof ref<boolean>>
  scaleFactor: ReturnType<typeof ref<number>>
  manualScaleFactor: ReturnType<typeof ref<number | null>>
  applyScaling: ReturnType<typeof ref<boolean>>
  scaleMode: ReturnType<typeof ref<'divide' | 'multiply' | 'none'>>
  headerHeight: ReturnType<typeof ref<number>>
  manualHeaderHeight: ReturnType<typeof ref<number | null>>
  calibrationCoefficients: ReturnType<typeof ref<CalibrationCoefficients | null>>
  isFullscreen: ReturnType<typeof ref<boolean>>
  skipCalibration: ReturnType<typeof ref<boolean>>
  updateWindowPosition: () => void
  updateHeaderHeight: (headerElement?: HTMLElement | null) => void
  connectWebSocket: () => void
  disconnectWebSocket: () => void
  toggleConnection: () => void
}

let sharedState: EyeTrackingState | null = null

export function useEyeTracking(options: EyeTrackingOptions = {}) {
  if (!sharedState) {
    sharedState = createEyeTrackingState(options)
  }

  return sharedState
}

function createEyeTrackingState(options: EyeTrackingOptions): EyeTrackingState {
  const {
    wsUrl: defaultWsUrl = 'ws://127.0.0.1:8765',
    autoConnect = false,
    onGazeUpdate = null,
    onTrackingDataUpdate = null,
    calibrationCoefficients: initialCalibrationCoefficients = null,
    isFullscreen: fullscreenOption = false,
    initialIsFullscreen = false,
    skipCalibration: initialSkipCalibration = false,
  } = options

  console.log('window.innerWidth', window.innerWidth);
  console.log('window.innerHeight', window.innerHeight);
  const wsUrl = ref(defaultWsUrl)
  const isConnected = ref(false)
  const connectionStatus = ref<WSConnectionStatus>('disconnected')
  const error = ref<string | null>(null)

  const gazePoint = ref<GazePoint | null>(null)
  const trackingData = ref<TrackingData | null>(null)
  const messageCount = ref(0)
  const fps = ref(0)


  const windowOffset = ref({ x: 0, y: 0 })
  const manualOffset = ref({ x: 0, y: 0 })
  const invertY = ref(false)
  const scaleFactor = ref(1.0)
  const manualScaleFactor = ref<number | null>(null)
  const applyScaling = ref(true)
  const scaleMode = ref<'divide' | 'multiply' | 'none'>('divide')
  const headerHeight = ref(80)
  const manualHeaderHeight = ref<number | null>(null)
  const calibrationCoefficients = ref<CalibrationCoefficients | null>(initialCalibrationCoefficients)
  const resolvedFullscreen =
    typeof fullscreenOption === 'object' ? fullscreenOption.value : fullscreenOption
  const isFullscreen = ref(resolvedFullscreen || initialIsFullscreen || false)
  const skipCalibration = ref(initialSkipCalibration)

  const frameTimes = ref<number[]>([])

  const updateFPS = () => {
    const now = performance.now()
    frameTimes.value.push(now)
    if (frameTimes.value.length > 60) {
      frameTimes.value.shift()
    }
    if (frameTimes.value.length > 1) {
      const elapsed = frameTimes.value[frameTimes.value.length - 1] - frameTimes.value[0]
      fps.value = ((frameTimes.value.length - 1) / elapsed) * 1000
    }
  }

  const handleGazeMessage = (raw: unknown) => {
    if (typeof raw !== 'object' || raw === null) {
      console.error('Invalid gaze message:', raw)
      error.value = INVALID_MESSAGE
      return
    }
    try {
      const data = raw as TrackingData

      trackingData.value = data
      if (onTrackingDataUpdate) {
        onTrackingDataUpdate(data)
      }

      // We will use the coordinates in percentages of the screen size, and then convert them to pixels based on the screen size.
      // NB: screen size is provided by browser and not the actual screen size: scale factor and also some space for the browser UI.

      let x = Math.max(0, Math.min((data.x ?? 0) * window.innerWidth, window.innerWidth))
      let y = Math.max(0, Math.min((data.y ?? 0) * window.innerHeight, window.innerHeight))

      // then apply calibration coefficients if they are available and calibration is not skipped
      if (calibrationCoefficients.value && !skipCalibration.value) {
        const calibrated = applyAffineTransformation({ x, y }, calibrationCoefficients.value)
        x = calibrated.x
        y = calibrated.y
      }

      gazePoint.value = { x, y }
      if (onGazeUpdate) {
        onGazeUpdate({ x, y })
      }

      messageCount.value += 1
      updateFPS()
    } catch (err) {
      console.error('Error handling gaze message:', err)
      error.value = INVALID_MESSAGE
    }
  }

  /** True between connectWebSocket() and disconnectWebSocket(): a drop is then an error. */
  let wantConnected = false

  const wsClient = createWSClient({
    url: () => wsUrl.value,
    ...GAZE_RECONNECT,
    onMessage: handleGazeMessage,
    onStatusChange: (status) => {
      connectionStatus.value = status
      isConnected.value = status === 'connected'
      if (status === 'connected') {
        error.value = null
        console.log('Gaze WebSocket connected')
        return
      }
      gazePoint.value = null
      if (status === 'disconnected' && wantConnected && error.value !== INVALID_URL_MESSAGE) {
        error.value = CONNECTION_LOST_MESSAGE
      }
    },
    onConnectError: (err) => {
      console.error('Gaze WebSocket connection error:', err)
      error.value = INVALID_URL_MESSAGE
    },
  })

  /** Connect to the bridge; if it is unreachable or drops later, retry until disconnected. */
  const connectWebSocket = () => {
    wantConnected = true
    error.value = null
    wsClient.enableReconnect(true)
    wsClient.connect()
  }

  const disconnectWebSocket = () => {
    wantConnected = false
    wsClient.disconnect()
  }

  const updateWindowPosition = () => {
    windowOffset.value = { x: 0, y: 0 }
  }

  const updateHeaderHeight = (headerElement?: HTMLElement | null) => {
    if (!headerElement) {
      return
    }
    const rect = headerElement.getBoundingClientRect()
    headerHeight.value = rect.height
  }

  const toggleConnection = () => {
    if (isConnected.value) {
      disconnectWebSocket()
    } else {
      connectWebSocket()
    }
  }

  if (autoConnect) {
    connectWebSocket()
  }

  return {
    wsUrl,
    isConnected,
    connectionStatus,
    gazePoint,
    trackingData,
    messageCount,
    fps,
    error,
    windowOffset,
    manualOffset,
    invertY,
    scaleFactor,
    manualScaleFactor,
    applyScaling,
    scaleMode,
    headerHeight,
    manualHeaderHeight,
    calibrationCoefficients,
    isFullscreen,
    skipCalibration,
    updateWindowPosition,
    updateHeaderHeight,
    connectWebSocket,
    disconnectWebSocket,
    toggleConnection,
  }
}
