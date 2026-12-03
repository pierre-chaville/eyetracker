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

  it('does not reconnect by itself after the bridge connection is lost (yet)', async () => {
    const { socket } = await connected()

    socket.serverDrop()
    vi.advanceTimersByTime(60_000)

    expect(FakeWebSocket.instances).toHaveLength(1)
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
