export type WSConnectionStatus =
  | 'connecting'
  | 'connected'
  | 'disconnected'
  | 'reconnecting'

export interface WSClientOptions {
  /** Server URL, or a getter read on every (re)connection (for a user-editable URL). */
  url: string | (() => string)
  /** Delay before the first retry (ms). */
  reconnectIntervalMs?: number
  /** Each further retry waits this many times longer (1 = fixed interval). */
  backoffFactor?: number
  /** Upper bound of the retry delay (ms). */
  maxReconnectIntervalMs?: number
  /** Retries after a lost or refused connection (`Infinity` = never give up). */
  maxReconnectAttempts?: number
  onMessage: (data: unknown) => void
  onStatusChange?: (status: WSConnectionStatus) => void
  /** The socket could not even be created (e.g. invalid URL). No retry follows. */
  onConnectError?: (error: unknown) => void
}

export function createWSClient(options: WSClientOptions) {
  const reconnectIntervalMs = options.reconnectIntervalMs ?? 3000
  const backoffFactor = options.backoffFactor ?? 1
  const maxReconnectIntervalMs = options.maxReconnectIntervalMs ?? Number.POSITIVE_INFINITY
  const maxReconnectAttempts = options.maxReconnectAttempts ?? 10
  let ws: WebSocket | null = null
  let reconnectAttempts = 0
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null
  let shouldReconnect = true

  function setStatus(status: WSConnectionStatus) {
    options.onStatusChange?.(status)
  }

  function resolveUrl(): string {
    return typeof options.url === 'function' ? options.url() : options.url
  }

  function clearReconnectTimer() {
    if (reconnectTimer !== null) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
  }

  /** Delay before retry number `attempt` (1-based). */
  function retryDelay(attempt: number): number {
    return Math.min(reconnectIntervalMs * backoffFactor ** (attempt - 1), maxReconnectIntervalMs)
  }

  function scheduleReconnect() {
    if (!shouldReconnect || reconnectAttempts >= maxReconnectAttempts) {
      return
    }
    reconnectAttempts += 1
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null
      open()
    }, retryDelay(reconnectAttempts))
    // "reconnecting" covers the wait too, so the UI can tell it apart from "stopped".
    setStatus('reconnecting')
  }

  function open() {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      return
    }
    setStatus(reconnectAttempts > 0 ? 'reconnecting' : 'connecting')

    let socket: WebSocket
    try {
      socket = new WebSocket(resolveUrl())
    } catch (error) {
      ws = null
      setStatus('disconnected')
      options.onConnectError?.(error)
      return
    }
    ws = socket

    // Events of a socket that has since been replaced or dropped by disconnect() are ignored.
    socket.onopen = () => {
      if (ws !== socket) return
      reconnectAttempts = 0
      setStatus('connected')
    }

    socket.onmessage = (event) => {
      if (ws !== socket) return
      let data: unknown
      try {
        data = JSON.parse(event.data)
      } catch {
        data = event.data
      }
      options.onMessage(data)
    }

    socket.onerror = () => {
      if (ws !== socket) return
      setStatus('disconnected')
    }

    socket.onclose = () => {
      if (ws !== socket) return
      ws = null
      setStatus('disconnected')
      scheduleReconnect()
    }
  }

  /** Connect now: cancels a pending retry; does nothing if a socket is open or opening. */
  function connect() {
    clearReconnectTimer()
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      return
    }
    reconnectAttempts = 0
    open()
  }

  /** Close the socket and stop reconnecting (until `enableReconnect(true)`). */
  function disconnect() {
    shouldReconnect = false
    clearReconnectTimer()
    const socket = ws
    ws = null
    socket?.close()
    setStatus('disconnected')
  }

  function send(message: object) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(message))
    }
  }

  function enableReconnect(enabled: boolean) {
    shouldReconnect = enabled
    if (!enabled) {
      clearReconnectTimer()
    }
  }

  return {
    connect,
    disconnect,
    send,
    enableReconnect,
  }
}
