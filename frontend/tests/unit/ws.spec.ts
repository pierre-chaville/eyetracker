import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { createWSClient, type WSConnectionStatus } from '../../src/services/ws'
import { FakeWebSocket } from './helpers/fakeWebSocket'

const URL = 'ws://localhost:8080/api/v1/ws/speech-to-text'
const INTERVAL_MS = 1000

function setup(maxReconnectAttempts = 3) {
  const onMessage = vi.fn<(data: unknown) => void>()
  const statuses: WSConnectionStatus[] = []
  const client = createWSClient({
    url: URL,
    reconnectIntervalMs: INTERVAL_MS,
    maxReconnectAttempts,
    onMessage,
    onStatusChange: (status) => statuses.push(status),
  })
  return { client, onMessage, statuses }
}

describe('createWSClient', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    FakeWebSocket.reset()
    vi.stubGlobal('WebSocket', FakeWebSocket)
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('reports connecting then connected', () => {
    const { client, statuses } = setup()

    client.connect()
    expect(FakeWebSocket.last.url).toBe(URL)
    FakeWebSocket.last.serverOpen()

    expect(statuses).toEqual(['connecting', 'connected'])
  })

  it('parses JSON messages and passes other text through as is', () => {
    const { client, onMessage } = setup()
    client.connect()
    FakeWebSocket.last.serverOpen()

    FakeWebSocket.last.serverMessage({ type: 'transcription', data: { text: 'bonjour' } })
    FakeWebSocket.last.serverMessage('not json')

    expect(onMessage.mock.calls).toEqual([
      [{ type: 'transcription', data: { text: 'bonjour' } }],
      ['not json'],
    ])
  })

  it('sends JSON only while the socket is open', () => {
    const { client } = setup()
    client.connect()
    client.send({ type: 'ignored' }) // still connecting: dropped, no throw

    FakeWebSocket.last.serverOpen()
    client.send({ type: 'start' })

    expect(FakeWebSocket.last.sent).toEqual(['{"type":"start"}'])
  })

  it('does not open a second socket while one is open', () => {
    const { client } = setup()
    client.connect()
    FakeWebSocket.last.serverOpen()

    client.connect()

    expect(FakeWebSocket.instances).toHaveLength(1)
  })

  it('reconnects after the interval when the connection drops', () => {
    const { client, statuses } = setup()
    client.connect()
    FakeWebSocket.last.serverOpen()

    FakeWebSocket.last.serverDrop()
    // Reported as lost, then as reconnecting while the retry waits.
    expect(statuses.slice(-2)).toEqual(['disconnected', 'reconnecting'])
    vi.advanceTimersByTime(INTERVAL_MS - 1)
    expect(FakeWebSocket.instances).toHaveLength(1)

    vi.advanceTimersByTime(1)
    expect(FakeWebSocket.instances).toHaveLength(2)
    expect(statuses.at(-1)).toBe('reconnecting')

    FakeWebSocket.last.serverOpen()
    expect(statuses.at(-1)).toBe('connected')
  })

  it('retries at a fixed interval by default (backoffFactor 1)', () => {
    const { client } = setup(5)
    client.connect()
    const createdAt: number[] = []

    for (let i = 0; i < 3; i += 1) {
      FakeWebSocket.last.serverDrop()
      vi.advanceTimersByTime(INTERVAL_MS)
      createdAt.push(Date.now())
    }

    expect(FakeWebSocket.instances).toHaveLength(4)
    expect(createdAt[2] - createdAt[1]).toBe(createdAt[1] - createdAt[0])
  })

  it('gives up after maxReconnectAttempts failed attempts', () => {
    const { client, statuses } = setup(2)
    client.connect()

    for (let i = 0; i < 5; i += 1) {
      FakeWebSocket.last.serverDrop()
      vi.advanceTimersByTime(INTERVAL_MS)
    }

    expect(FakeWebSocket.instances).toHaveLength(3) // first try + 2 retries
    expect(statuses.at(-1)).toBe('disconnected')
  })

  it('resets the attempt counter after a successful reconnection', () => {
    const { client } = setup(1)
    client.connect()

    for (let i = 0; i < 3; i += 1) {
      FakeWebSocket.last.serverOpen()
      FakeWebSocket.last.serverDrop()
      vi.advanceTimersByTime(INTERVAL_MS)
    }

    expect(FakeWebSocket.instances).toHaveLength(4)
  })

  it('disconnect() closes the socket and stops reconnecting', () => {
    const { client, statuses } = setup()
    client.connect()
    const socket = FakeWebSocket.last
    socket.serverOpen()

    client.disconnect()
    vi.advanceTimersByTime(10 * INTERVAL_MS)

    expect(socket.readyState).toBe(FakeWebSocket.CLOSED)
    expect(FakeWebSocket.instances).toHaveLength(1)
    expect(statuses.at(-1)).toBe('disconnected')
  })

  it('after disconnect(), reconnection needs enableReconnect(true) (as useSTTEvents does)', () => {
    const { client } = setup()
    client.connect()
    client.disconnect()

    client.connect()
    FakeWebSocket.last.serverDrop()
    vi.advanceTimersByTime(INTERVAL_MS)
    expect(FakeWebSocket.instances).toHaveLength(2) // no retry

    client.enableReconnect(true)
    client.connect()
    FakeWebSocket.last.serverDrop()
    vi.advanceTimersByTime(INTERVAL_MS)
    expect(FakeWebSocket.instances).toHaveLength(4) // retried
  })

  it('cancels a pending retry on disconnect()', () => {
    const { client } = setup()
    client.connect()
    FakeWebSocket.last.serverDrop() // retry scheduled

    client.disconnect()
    vi.advanceTimersByTime(10 * INTERVAL_MS)

    expect(FakeWebSocket.instances).toHaveLength(1)
  })

  it('cancels a pending retry on enableReconnect(false)', () => {
    const { client } = setup()
    client.connect()
    FakeWebSocket.last.serverDrop()

    client.enableReconnect(false)
    vi.advanceTimersByTime(10 * INTERVAL_MS)

    expect(FakeWebSocket.instances).toHaveLength(1)
  })

  it('opens a single socket when connect() is called while connecting', () => {
    const { client } = setup()

    client.connect()
    client.connect()

    expect(FakeWebSocket.instances).toHaveLength(1)
  })

  it('connect() during a pending retry connects at once, without a second socket later', () => {
    const { client, statuses } = setup()
    client.connect()
    FakeWebSocket.last.serverDrop()

    client.connect()
    expect(FakeWebSocket.instances).toHaveLength(2)
    expect(statuses.at(-1)).toBe('connecting')

    vi.advanceTimersByTime(10 * INTERVAL_MS)
    expect(FakeWebSocket.instances).toHaveLength(2)
  })

  it('ignores late events of a socket it no longer uses', () => {
    const { client, onMessage, statuses } = setup()
    client.connect()
    const old = FakeWebSocket.last
    old.serverOpen()
    client.disconnect()
    client.enableReconnect(true)
    client.connect()
    const current = FakeWebSocket.last
    current.serverOpen()
    const statusCount = statuses.length

    // A browser may deliver these after the socket was replaced.
    old.serverMessage({ type: 'stale' })
    old.onclose?.({ code: 1006 } as CloseEvent)
    vi.advanceTimersByTime(10 * INTERVAL_MS)

    expect(onMessage).not.toHaveBeenCalled()
    expect(statuses).toHaveLength(statusCount)
    expect(FakeWebSocket.instances).toHaveLength(2)
    expect(current.readyState).toBe(FakeWebSocket.OPEN)
  })

  it('a manual connect() after giving up starts a fresh series of retries', () => {
    const { client } = setup(1)
    client.connect()
    FakeWebSocket.last.serverDrop()
    vi.advanceTimersByTime(INTERVAL_MS)
    FakeWebSocket.last.serverDrop() // gave up: 2 sockets
    vi.advanceTimersByTime(10 * INTERVAL_MS)
    expect(FakeWebSocket.instances).toHaveLength(2)

    client.connect()
    FakeWebSocket.last.serverDrop()
    vi.advanceTimersByTime(INTERVAL_MS)

    expect(FakeWebSocket.instances).toHaveLength(4)
  })

  it('backs off exponentially up to the maximum delay, without giving up', () => {
    const client = createWSClient({
      url: URL,
      reconnectIntervalMs: 1000,
      backoffFactor: 2,
      maxReconnectIntervalMs: 5000,
      maxReconnectAttempts: Number.POSITIVE_INFINITY,
      onMessage: vi.fn(),
    })
    client.connect()
    const delays: number[] = []

    for (let i = 0; i < 6; i += 1) {
      const droppedAt = Date.now()
      FakeWebSocket.last.serverDrop()
      const count = FakeWebSocket.instances.length
      while (FakeWebSocket.instances.length === count) vi.advanceTimersByTime(100)
      delays.push(Date.now() - droppedAt)
    }

    expect(delays).toEqual([1000, 2000, 4000, 5000, 5000, 5000])
  })

  it('reads the URL from a getter on every connection', () => {
    let url = 'ws://first'
    const client = createWSClient({ url: () => url, reconnectIntervalMs: INTERVAL_MS, onMessage: vi.fn() })
    client.connect()
    url = 'ws://second'

    FakeWebSocket.last.serverDrop()
    vi.advanceTimersByTime(INTERVAL_MS)

    expect(FakeWebSocket.instances.map((s) => s.url)).toEqual(['ws://first', 'ws://second'])
  })

  it('reports an invalid URL through onConnectError, without retrying', () => {
    FakeWebSocket.invalidUrls.add('nonsense')
    const onConnectError = vi.fn()
    const statuses: WSConnectionStatus[] = []
    const client = createWSClient({
      url: 'nonsense',
      onMessage: vi.fn(),
      onConnectError,
      onStatusChange: (s) => statuses.push(s),
    })

    expect(() => client.connect()).not.toThrow()
    vi.advanceTimersByTime(60_000)

    expect(onConnectError).toHaveBeenCalledWith(expect.any(SyntaxError))
    expect(statuses).toEqual(['connecting', 'disconnected'])
    expect(FakeWebSocket.instances).toHaveLength(0)
  })
})
