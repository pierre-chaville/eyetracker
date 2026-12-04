import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, nextTick, ref, type EffectScope } from 'vue'

import type { WSConnectionStatus } from '../../src/services/ws'
import {
  READY_MS,
  SILENCE_ENDPOINT_MS,
  SPEECH_LEVEL,
  SPEECH_TIMEOUT_MS,
  useCaptureStatus,
} from '../../src/composables/useCaptureStatus'

const QUIET = SPEECH_LEVEL / 3
const LOUD = SPEECH_LEVEL + 0.2

describe('useCaptureStatus', () => {
  let scope: EffectScope
  let clock: number

  function setup() {
    const inputs = {
      active: ref(true),
      connection: ref<WSConnectionStatus>('connected'),
      capturePaused: ref(false),
      processing: ref(false),
      audioLevel: ref(QUIET),
    }
    const capture = scope.run(() => useCaptureStatus({ ...inputs, now: () => clock }))!
    /** Let time pass in 100 ms ticks, as the interval does. */
    const advance = (ms: number) => {
      for (let elapsed = 0; elapsed < ms; elapsed += 100) {
        clock += 100
        vi.advanceTimersByTime(100)
      }
    }
    return { ...inputs, capture, advance }
  }

  beforeEach(() => {
    vi.useFakeTimers()
    clock = 10_000
    scope = effectScope()
  })

  afterEach(() => {
    scope.stop()
    vi.useRealTimers()
  })

  it('listens while a session runs and nothing is said', () => {
    const { capture } = setup()

    expect(capture.status.value).toBe('listening')
    expect(capture.pausedReason.value).toBeNull()
    expect(capture.silenceRemaining.value).toBeNull()
  })

  it('is paused, with the reason, when the microphone cannot hear the caregiver', () => {
    const { capture, active, connection, capturePaused } = setup()

    capturePaused.value = true
    expect([capture.status.value, capture.pausedReason.value]).toEqual(['paused', 'speaking_aloud'])

    connection.value = 'reconnecting'
    expect([capture.status.value, capture.pausedReason.value]).toEqual(['paused', 'disconnected'])

    active.value = false
    expect([capture.status.value, capture.pausedReason.value]).toEqual(['paused', 'off'])
  })

  it('shows speech from the first detection until the sentence is finalized', () => {
    const { capture, processing } = setup()

    capture.speechActivity()
    expect(capture.status.value).toBe('speech')

    capture.speechEnded()
    processing.value = true
    expect(capture.status.value).toBe('processing')
  })

  it('shows "ready" for a moment when new choices arrive, then listens again', () => {
    const { capture, processing, advance } = setup()
    processing.value = true

    capture.choicesReady()
    processing.value = false
    expect(capture.status.value).toBe('ready')

    advance(READY_MS)
    expect(capture.status.value).toBe('listening')
  })

  it('counts down the silence before the end of the sentence', () => {
    const { capture, audioLevel, advance } = setup()
    audioLevel.value = LOUD
    capture.speechActivity()
    advance(500)
    expect(capture.silenceRemaining.value).toBeNull()

    audioLevel.value = QUIET
    advance(100) // the silence starts here
    advance(SILENCE_ENDPOINT_MS / 2)
    expect(capture.silenceRemaining.value).toBeCloseTo(0.5, 1)

    audioLevel.value = LOUD // the caregiver goes on speaking: the countdown stops
    advance(100)
    expect(capture.silenceRemaining.value).toBeNull()
    expect(capture.status.value).toBe('speech')
  })

  it('new words restart the countdown', () => {
    const { capture, advance } = setup()
    capture.speechActivity()
    advance(SILENCE_ENDPOINT_MS / 2 + 100)
    expect(capture.silenceRemaining.value).toBeLessThan(0.6)

    capture.speechActivity()
    expect(capture.silenceRemaining.value).toBeNull()
    advance(100)
    expect(capture.silenceRemaining.value).toBe(1)
  })

  it('speech without new words ends on its own, even without a final sentence', () => {
    const { capture, advance } = setup()
    capture.speechActivity('tu')

    advance(SPEECH_TIMEOUT_MS)
    expect(capture.status.value).toBe('speech')
    advance(200)
    expect(capture.status.value).toBe('listening')
  })

  it('ignores activity without words', () => {
    const { capture } = setup()

    capture.speechActivity('  ')

    expect(capture.status.value).toBe('listening')
  })

  it('a pause ends the speech in progress and ignores speech until it is over', async () => {
    const { capture, capturePaused } = setup()
    capture.speechActivity()

    capturePaused.value = true
    await nextTick()
    capture.speechActivity()
    expect(capture.status.value).toBe('paused')

    capturePaused.value = false
    await nextTick()
    expect(capture.status.value).toBe('listening')
  })

  it('processing wins over the pause while the app speaks a selected answer', () => {
    const { capture, capturePaused, processing } = setup()

    capturePaused.value = true
    processing.value = true

    expect(capture.status.value).toBe('processing')
  })

  it('stops its timer with its scope', () => {
    setup()
    expect(vi.getTimerCount()).toBe(1)

    scope.stop()

    expect(vi.getTimerCount()).toBe(0)
  })
})
