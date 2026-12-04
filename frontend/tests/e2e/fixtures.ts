/**
 * Fakes for end-to-end tests, installed in the browser before each test:
 * - `backend`: the FastAPI HTTP API and the speech-to-text WebSocket (fixed answers, records
 *   what the app sends).
 * - `gaze`: the C# Tobii bridge WebSocket on ws://127.0.0.1:8765, streaming a gaze point the
 *   test moves around, at ~30 Hz like the real bridge.
 */
import { test as base, expect, type Locator, type Page, type Route, type WebSocketRoute } from '@playwright/test'

export { expect }

const API_PREFIX = '/api/v1'
const GAZE_WS_URL = 'ws://127.0.0.1:8765'
const GAZE_INTERVAL_MS = 33

/** Short dwell settings so the tests run fast (served as the app config). */
export const DWELL = {
  dwellMs: 600,
  startDelayMs: 100,
  graceMs: 250,
  cooldownMs: 300,
} as const

export const CHOICES = ['Water', 'Eat', 'Play', 'Sleep']

/** Keyboard: 2 predictive cells over a 2 × 3 layout (one empty cell). */
export const PREDICTIONS = ['I want water', 'Hello']
export const KEYBOARD_LAYOUT = {
  id: 1,
  name: 'Test layout',
  description: null,
  rows: 2,
  columns: 3,
  predictive_cells: 2,
  cells: [
    ['A', 'B', '#Yes'],
    ['C', 'D', ''],
  ],
  sort_order: 0,
  created_at: '2026-01-01T00:00:00',
  updated_at: '2026-01-01T00:00:00',
}

type Json = Record<string, unknown>

export class FakeBackend {
  /** Bodies of POST /communication/select, in order. */
  readonly selections: Json[] = []
  choiceRequests = 0
  /** Calls without a fake answer (answered 404). */
  readonly unexpected: string[] = []
  /** Bodies of POST /keyboard/session-selection (keys typed), in order. */
  readonly keyboardSelections: Json[] = []
  predictionRequests = 0
  /** Delay before POST /communication/choices and /keyboard/predictions answer (to observe "processing"). */
  choicesDelayMs = 0
  /** Setup option "Sounds when the caregiver speaks", as served by GET /config. */
  captureSound = true

  private speech: WebSocketRoute | null = null

  async install(page: Page): Promise<void> {
    await page.route(/^http:\/\/localhost:8080\/api\/v1\//, (route) => this.handle(route))
    await page.routeWebSocket(/\/api\/v1\/ws\/speech-to-text$/, (ws) => {
      this.speech = ws
      ws.send(JSON.stringify({ type: 'connected', data: { message: 'WebSocket connected' }, timestamp: new Date().toISOString() }))
      ws.onMessage((message) => ws.send(JSON.stringify({ type: 'pong', data: message })))
    })
  }

  get isSpeechConnected(): boolean {
    return this.speech !== null
  }

  /** Push a speech-to-text event, as the backend does while the microphone captures. */
  sendSpeechEvent(type: string, data: Json = {}): void {
    if (!this.speech) throw new Error('The app has no speech-to-text WebSocket open')
    this.speech.send(JSON.stringify({ type, data, timestamp: new Date().toISOString() }))
  }

  private async handle(route: Route): Promise<void> {
    const request = route.request()
    const path = new URL(request.url()).pathname.slice(API_PREFIX.length)
    const key = `${request.method()} ${path}`
    const json = (body: unknown) => route.fulfill({ json: body })

    if (key === 'GET /config') {
      return json({
        eye_tracking: {
          dwell_time: DWELL.dwellMs / 1000,
          dwell_start_delay_ms: DWELL.startDelayMs,
          dwell_grace_ms: DWELL.graceMs,
          selection_cooldown_ms: DWELL.cooldownMs,
          dwell_feedback: 'fill_bottom',
          selection_sound: false,
          capture_sound: this.captureSound,
          show_gaze_cursor: false,
        },
      })
    }
    if (key === 'GET /users' || key === 'GET /caregivers') return json([])
    if (key === 'GET /keyboards') return json([KEYBOARD_LAYOUT])
    if (/^(POST|PUT) \/keyboard\/sessions(\/\d+)?$/.test(key)) return json({ id: 1 })
    if (key === 'POST /keyboard/predictions') {
      this.predictionRequests += 1
      if (this.choicesDelayMs > 0) await new Promise((resolve) => setTimeout(resolve, this.choicesDelayMs))
      return json({ words: PREDICTIONS })
    }
    if (key === 'POST /keyboard/session-selection') {
      this.keyboardSelections.push(request.postDataJSON() as Json)
      return json({ success: true })
    }
    if (key === 'POST /keyboard/tts') return json({ success: true })
    if (key === 'GET /speech-to-text/status') return json({ is_active: false, websocket_connections: 0 })
    if (key === 'POST /speech-to-text/start' || key === 'POST /speech-to-text/stop') {
      return json({ success: true, message: 'ok' })
    }
    if (/^(POST|PUT) \/communication\/sessions(\/\d+)?$/.test(key)) return json({ id: 1 })
    if (key === 'POST /communication/choices') {
      this.choiceRequests += 1
      if (this.choicesDelayMs > 0) await new Promise((resolve) => setTimeout(resolve, this.choicesDelayMs))
      return json({ choices: CHOICES.map((text, i) => ({ id: `c${i + 1}`, text })) })
    }
    if (key === 'POST /communication/select') {
      this.selections.push(request.postDataJSON() as Json)
      return json({ success: true })
    }

    this.unexpected.push(key)
    return route.fulfill({ status: 404, json: { detail: `No fake for ${key}` } })
  }
}

export class FakeGazeBridge {
  /** Every connection the app opened (refused ones included). */
  readonly connections: WebSocketRoute[] = []
  /** When true, new connections are closed at once (bridge not running). */
  refuseConnections = false

  private open: WebSocketRoute | null = null
  private point: { x: number; y: number } | null = null
  private timer: ReturnType<typeof setInterval> | null = null
  private viewport = { width: 1, height: 1 }

  async install(page: Page): Promise<void> {
    this.viewport = page.viewportSize() ?? this.viewport
    await page.routeWebSocket(GAZE_WS_URL, (ws) => {
      this.connections.push(ws)
      if (this.refuseConnections) {
        void ws.close({ code: 1006, reason: 'bridge not running' })
        return
      }
      this.open = ws
      ws.onClose(() => {
        if (this.open === ws) this.open = null
      })
    })
    this.timer = setInterval(() => this.sendGaze(), GAZE_INTERVAL_MS)
  }

  get isConnected(): boolean {
    return this.open !== null
  }

  /** Stream gaze at a point of the viewport (CSS pixels); null = no gaze sent. */
  lookAtPoint(point: { x: number; y: number } | null): void {
    this.point = point
  }

  /** Stream gaze at the centre of an element, once its position has settled. */
  async lookAt(target: Locator): Promise<void> {
    this.lookAtPoint(await stableCenter(target))
  }

  /** The bridge goes away: the open connection is closed by the server side. */
  async drop(): Promise<void> {
    const ws = this.open
    this.open = null
    await ws?.close({ code: 1006, reason: 'bridge stopped' })
  }

  dispose(): void {
    if (this.timer) clearInterval(this.timer)
  }

  private sendGaze(): void {
    if (!this.open || !this.point) return
    this.open.send(
      JSON.stringify({
        x: this.point.x / this.viewport.width,
        y: this.point.y / this.viewport.height,
        valid: true,
      }),
    )
  }
}

/** Centre of an element, read until two reads agree (layout changes when going fullscreen). */
async function stableCenter(target: Locator): Promise<{ x: number; y: number }> {
  let previous: string | null = null
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const box = await target.boundingBox()
    if (box) {
      const center = { x: Math.round(box.x + box.width / 2), y: Math.round(box.y + box.height / 2) }
      const key = `${center.x},${center.y}`
      if (key === previous) return center
      previous = key
    }
    await target.page().waitForTimeout(100)
  }
  throw new Error('Element position did not settle')
}

export const test = base.extend<{ backend: FakeBackend; gaze: FakeGazeBridge }>({
  backend: async ({ page }, use, testInfo) => {
    const backend = new FakeBackend()
    await backend.install(page)
    await use(backend)
    if (backend.unexpected.length) {
      testInfo.annotations.push({ type: 'unfaked API calls', description: backend.unexpected.join(', ') })
    }
  },
  gaze: async ({ page }, use) => {
    const gaze = new FakeGazeBridge()
    await gaze.install(page)
    await use(gaze)
    gaze.dispose()
  },
})
