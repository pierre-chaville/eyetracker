import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { CalibrationCoefficients } from '../../src/types/tracking'
import { FakeWebSocket } from './helpers/fakeWebSocket'

const WIDTH = 1000
const HEIGHT = 500

type UseEyeTracking = typeof import('../../src/composables/useEyeTracking').useEyeTracking

/** useEyeTracking keeps one state per module: load a fresh module for every test. */
async function loadUseEyeTracking(): Promise<UseEyeTracking> {
  vi.resetModules()
  return (await import('../../src/composables/useEyeTracking')).useEyeTracking
}

async function connected(options: Parameters<UseEyeTracking>[0] = {}) {
  const useEyeTracking = await loadUseEyeTracking()
  const state = useEyeTracking(options)
  state.connectWebSocket()
  const socket = FakeWebSocket.last
  socket.serverOpen()
  return { state, socket, useEyeTracking }
}

describe('useEyeTracking', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    FakeWebSocket.reset()
    vi.stubGlobal('WebSocket', FakeWebSocket)
    vi.stubGlobal('window', { innerWidth: WIDTH, innerHeight: HEIGHT })
    vi.spyOn(console, 'log').mockImplementation(() => {})
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('connects to the Tobii bridge on 127.0.0.1:8765 by default', async () => {
    const { state, socket } = await connected()

    expect(socket.url).toBe('ws://127.0.0.1:8765')
    expect(state.isConnected.value).toBe(true)
    expect(state.error.value).toBeNull()
  })

  it('converts normalised gaze (0–1) to window pixels', async () => {
    const onGazeUpdate = vi.fn()
    const { state, socket } = await connected({ onGazeUpdate })

    socket.serverMessage({ x: 0.5, y: 0.25, valid: true })

    expect(state.gazePoint.value).toEqual({ x: 500, y: 125 })
    expect(state.trackingData.value).toEqual({ x: 0.5, y: 0.25, valid: true })
    expect(state.messageCount.value).toBe(1)
    expect(onGazeUpdate).toHaveBeenCalledWith({ x: 500, y: 125 })
  })

  it('clamps gaze outside the window to its edges, and treats missing values as 0', async () => {
    const { state, socket } = await connected()

    socket.serverMessage({ x: 1.4, y: -0.2 })
    expect(state.gazePoint.value).toEqual({ x: WIDTH, y: 0 })

    socket.serverMessage({ y: 0.5 })
    expect(state.gazePoint.value).toEqual({ x: 0, y: 250 })
  })

  it('applies the calibration unless it is skipped', async () => {
    const coefficients: CalibrationCoefficients = { a0: 10, a1: 1, a2: 0, b0: -20, b1: 0, b2: 1 }
    const { state, socket } = await connected({ calibrationCoefficients: coefficients })

    socket.serverMessage({ x: 0.5, y: 0.5 })
    expect(state.gazePoint.value).toEqual({ x: 510, y: 230 })

    state.skipCalibration.value = true
    socket.serverMessage({ x: 0.5, y: 0.5 })
    expect(state.gazePoint.value).toEqual({ x: 500, y: 250 })
  })

  it('calibrates after clamping, so a calibrated point can leave the window', async () => {
    const coefficients: CalibrationCoefficients = { a0: 50, a1: 1, a2: 0, b0: 0, b1: 0, b2: 1 }
    const { state, socket } = await connected({ calibrationCoefficients: coefficients })

    socket.serverMessage({ x: 1, y: 0.5 })

    expect(state.gazePoint.value?.x).toBe(WIDTH + 50)
  })

  it('keeps the last gaze point and reports an error on an invalid message', async () => {
    const { state, socket } = await connected()
    socket.serverMessage({ x: 0.1, y: 0.1 })

    socket.serverMessage('{not json')

    expect(state.error.value).toBe('Invalid message format')
    expect(state.gazePoint.value).toEqual({ x: 100, y: 50 })
    expect(state.messageCount.value).toBe(1)
  })

  it('estimates the message rate', async () => {
    const now = vi.spyOn(performance, 'now')
    const { state, socket } = await connected()

    for (let i = 0; i < 4; i += 1) {
      now.mockReturnValue(1000 + (i * 1000) / 30)
      socket.serverMessage({ x: 0.5, y: 0.5 })
    }

    expect(state.fps.value).toBeCloseTo(30, 6)
  })

  it('clears the gaze point when the bridge connection is lost', async () => {
    const { state, socket } = await connected()
    socket.serverMessage({ x: 0.5, y: 0.5 })

    socket.serverDrop()

    expect(state.isConnected.value).toBe(false)
    expect(state.gazePoint.value).toBeNull()
    expect(state.error.value).toBe('Connection error. Make sure the C# app is running.')
  })

  it('reconnects when the bridge comes back, with growing delays, and clears the error', async () => {
    const { state } = await connected()
    const delays: number[] = []

    for (let i = 0; i < 6; i += 1) {
      const droppedAt = Date.now()
      FakeWebSocket.last.serverDrop() // bridge down: each retry is refused
      expect(state.isConnected.value).toBe(false)
      const count = FakeWebSocket.instances.length
      while (FakeWebSocket.instances.length === count) vi.advanceTimersByTime(100)
      delays.push(Date.now() - droppedAt)
      expect(state.connectionStatus.value).toBe('reconnecting')
    }
    expect(delays).toEqual([1000, 2000, 4000, 8000, 10_000, 10_000])
    expect(state.error.value).toBe('Connection error. Make sure the C# app is running.')

    FakeWebSocket.last.serverOpen() // bridge is back
    FakeWebSocket.last.serverMessage({ x: 0.5, y: 0.5 })

    expect(state.isConnected.value).toBe(true)
    expect(state.connectionStatus.value).toBe('connected')
    expect(state.error.value).toBeNull()
    expect(state.gazePoint.value).toEqual({ x: 500, y: 250 })
  })

  it('keeps retrying when the bridge is not running at start', async () => {
    const useEyeTracking = await loadUseEyeTracking()
    const state = useEyeTracking()

    state.connectWebSocket()
    for (let elapsed = 0; elapsed < 10 * 60_000; elapsed += 100) {
      const socket = FakeWebSocket.last
      if (socket.readyState === FakeWebSocket.CONNECTING) socket.serverDrop() // refused
      vi.advanceTimersByTime(100)
    }

    // 1 + 2 + 4 + 8 s, then one attempt every 10 s: about 63 attempts in 10 minutes.
    expect(FakeWebSocket.instances.length).toBeGreaterThan(55)
    expect(state.connectionStatus.value).toBe('reconnecting')
  })

  it('starts over with a short delay after a successful reconnection', async () => {
    const { state } = await connected()
    FakeWebSocket.last.serverDrop()
    vi.advanceTimersByTime(1000)
    FakeWebSocket.last.serverDrop()
    vi.advanceTimersByTime(2000)
    FakeWebSocket.last.serverOpen()
    expect(state.isConnected.value).toBe(true)

    FakeWebSocket.last.serverDrop()
    vi.advanceTimersByTime(1000)

    expect(FakeWebSocket.instances).toHaveLength(4)
  })

  it('a manual disconnect stops reconnecting and is not reported as an error', async () => {
    const { state } = await connected()
    FakeWebSocket.last.serverDrop() // retry pending

    state.disconnectWebSocket()
    vi.advanceTimersByTime(60_000)

    expect(FakeWebSocket.instances).toHaveLength(1)
    expect(state.connectionStatus.value).toBe('disconnected')

    state.connectWebSocket()
    FakeWebSocket.last.serverOpen()
    state.disconnectWebSocket()
    expect(state.error.value).toBeNull()
  })

  it('connecting by hand while a retry is pending connects at once, with one socket', async () => {
    const { state } = await connected()
    FakeWebSocket.last.serverDrop()

    state.toggleConnection() // not connected: connect now (e.g. Home.vue on mount)
    expect(FakeWebSocket.instances).toHaveLength(2)

    vi.advanceTimersByTime(60_000)
    expect(FakeWebSocket.instances).toHaveLength(2)
  })

  it('uses an edited URL on the next retry', async () => {
    const { state } = await connected()

    state.wsUrl.value = 'ws://other-host:8765'
    FakeWebSocket.last.serverDrop()
    vi.advanceTimersByTime(1000)

    expect(FakeWebSocket.last.url).toBe('ws://other-host:8765')
  })

  it('reports an invalid URL without retrying', async () => {
    FakeWebSocket.invalidUrls.add('not a url')
    const useEyeTracking = await loadUseEyeTracking()
    const state = useEyeTracking({ wsUrl: 'not a url' })

    state.connectWebSocket()
    vi.advanceTimersByTime(60_000)

    expect(state.error.value).toBe('Failed to connect. Check the WebSocket URL.')
    expect(FakeWebSocket.instances).toHaveLength(0)
    expect(state.connectionStatus.value).toBe('disconnected')
  })

  it('rejects messages that are not JSON objects', async () => {
    const { state, socket } = await connected()

    socket.serverMessage('123')

    expect(state.error.value).toBe('Invalid message format')
    expect(state.messageCount.value).toBe(0)
  })

  it('does not open a second socket while connected; toggleConnection disconnects', async () => {
    const { state, socket } = await connected()

    state.connectWebSocket()
    expect(FakeWebSocket.instances).toHaveLength(1)

    state.toggleConnection()
    expect(socket.readyState).toBe(FakeWebSocket.CLOSED)
    expect(state.isConnected.value).toBe(false)

    state.toggleConnection()
    expect(FakeWebSocket.instances).toHaveLength(2)
  })

  it('shares one state across callers; options after the first call are ignored', async () => {
    const { state, useEyeTracking } = await connected({ wsUrl: 'ws://first:1' })

    const again = useEyeTracking({ wsUrl: 'ws://second:2' })

    expect(again).toBe(state)
    expect(again.wsUrl.value).toBe('ws://first:1')
  })

  it('connects immediately with autoConnect', async () => {
    const useEyeTracking = await loadUseEyeTracking()

    useEyeTracking({ autoConnect: true, wsUrl: 'ws://bridge:9000' })

    expect(FakeWebSocket.last.url).toBe('ws://bridge:9000')
  })
})
