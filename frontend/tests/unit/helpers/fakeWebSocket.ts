/**
 * In-memory stand-in for the browser WebSocket, driven by the test.
 * Install with `vi.stubGlobal('WebSocket', FakeWebSocket)`; call `FakeWebSocket.reset()` before each test.
 */
export class FakeWebSocket {
  static readonly CONNECTING = 0
  static readonly OPEN = 1
  static readonly CLOSING = 2
  static readonly CLOSED = 3

  /** Every socket created, in order. */
  static instances: FakeWebSocket[] = []

  /** URLs the constructor rejects, as browsers do with a SyntaxError for an invalid URL. */
  static invalidUrls = new Set<string>()

  static reset(): void {
    FakeWebSocket.instances = []
    FakeWebSocket.invalidUrls = new Set()
  }

  static get last(): FakeWebSocket {
    const socket = FakeWebSocket.instances[FakeWebSocket.instances.length - 1]
    if (!socket) throw new Error('No WebSocket was created')
    return socket
  }

  readonly url: string
  readyState: number = FakeWebSocket.CONNECTING
  readonly sent: string[] = []

  onopen: ((event: Event) => void) | null = null
  onmessage: ((event: MessageEvent) => void) | null = null
  onerror: ((event: Event) => void) | null = null
  onclose: ((event: CloseEvent) => void) | null = null

  constructor(url: string) {
    if (FakeWebSocket.invalidUrls.has(url)) throw new SyntaxError(`Invalid URL: ${url}`)
    this.url = url
    FakeWebSocket.instances.push(this)
  }

  send(data: string): void {
    if (this.readyState !== FakeWebSocket.OPEN) throw new Error('send() on a socket that is not open')
    this.sent.push(data)
  }

  /** Client-side close (as `ws.close()`). */
  close(): void {
    if (this.readyState === FakeWebSocket.CLOSED) return
    this.readyState = FakeWebSocket.CLOSED
    this.onclose?.({ code: 1000 } as CloseEvent)
  }

  // --- Driven by the test (server side) ---------------------------------------------------

  serverOpen(): void {
    this.readyState = FakeWebSocket.OPEN
    this.onopen?.({} as Event)
  }

  serverMessage(data: unknown): void {
    const payload = typeof data === 'string' ? data : JSON.stringify(data)
    this.onmessage?.({ data: payload } as MessageEvent)
  }

  /** Connection lost or refused: error then close, as browsers do. */
  serverDrop(): void {
    this.onerror?.({} as Event)
    this.readyState = FakeWebSocket.CLOSED
    this.onclose?.({ code: 1006 } as CloseEvent)
  }
}
