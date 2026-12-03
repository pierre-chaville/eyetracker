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
    expect(statuses.at(-1)).toBe('disconnected')
    vi.advanceTimersByTime(INTERVAL_MS - 1)
    expect(FakeWebSocket.instances).toHaveLength(1)

    vi.advanceTimersByTime(1)
    expect(FakeWebSocket.instances).toHaveLength(2)
    expect(statuses.at(-1)).toBe('reconnecting')

    FakeWebSocket.last.serverOpen()
    expect(statuses.at(-1)).toBe('connected')
  })

  it('retries at a fixed interval (no exponential backoff yet)', () => {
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

  // Known bugs, recorded with `it.fails`: these pass while the bug exists. Once fixed,
  // Vitest reports them as failing: then switch them to `it`.

  it.fails('BUG: a retry already scheduled still reconnects after disconnect()', () => {
    const { client } = setup()
    client.connect()
    FakeWebSocket.last.serverDrop() // retry scheduled

    client.disconnect()
    vi.advanceTimersByTime(INTERVAL_MS)

    expect(FakeWebSocket.instances).toHaveLength(1)
  })

  it.fails('BUG: connect() while still connecting opens a second socket', () => {
    const { client } = setup()

    client.connect()
    client.connect()

    expect(FakeWebSocket.instances).toHaveLength(1)
  })
})
