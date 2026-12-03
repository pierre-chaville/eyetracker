import { afterEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'

import { useDwellSelection } from '../../src/composables/useDwellSelection'

const FRAME_MS = 20
const DWELL_MS = 1000
const GRACE_MS = 300
const COOLDOWN_MS = 500
const START_DELAY_MS = 200

function setup(overrides: Partial<Record<'dwellMs' | 'graceMs' | 'cooldownMs' | 'startDelayMs', number>> = {}) {
  const onSelect = vi.fn<(cell: number, dwellMs: number) => void>()
  const dwell = useDwellSelection({
    dwellMs: ref(overrides.dwellMs ?? DWELL_MS),
    graceMs: ref(overrides.graceMs ?? GRACE_MS),
    cooldownMs: ref(overrides.cooldownMs ?? COOLDOWN_MS),
    startDelayMs: ref(overrides.startDelayMs ?? START_DELAY_MS),
    onSelect,
  })
  let now = 0

  /** Feed `cell` for `durationMs` at one frame every FRAME_MS (the first frame is at the current time). */
  function look(cell: number | null, durationMs: number): void {
    const end = now + durationMs
    while (now < end) {
      dwell.update(cell, now)
      now += FRAME_MS
    }
  }

  return { dwell, onSelect, look, at: () => now }
}

describe('useDwellSelection', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('highlights the cell immediately but does not fill it before the start delay', () => {
    const { dwell, look } = setup()

    look(3, START_DELAY_MS) // frames at 0..180 ms

    expect(dwell.gazeCell.value).toBe(3)
    expect(dwell.progress.value).toEqual({})
  })

  it('fills at 1/dwellMs per ms once the start delay has passed', () => {
    const { dwell, look } = setup()

    look(3, START_DELAY_MS + 5 * FRAME_MS) // 5 filling frames after the delay

    expect(dwell.progress.value[3]).toBeCloseTo((5 * FRAME_MS) / DWELL_MS, 6)
    expect(dwell.leadingProgress()).toBeCloseTo(0.1, 6)
  })

  it('selects once after start delay + dwell time and reports the time on the cell', () => {
    const { dwell, onSelect, look } = setup()

    look(2, START_DELAY_MS + DWELL_MS + 4 * FRAME_MS)

    expect(onSelect).toHaveBeenCalledTimes(1)
    const [cell, dwellMs] = onSelect.mock.calls[0]
    expect(cell).toBe(2)
    expect(dwellMs).toBeGreaterThanOrEqual(START_DELAY_MS + DWELL_MS - 2 * FRAME_MS)
    expect(dwellMs).toBeLessThanOrEqual(START_DELAY_MS + DWELL_MS + FRAME_MS)
    expect(dwell.selectedCell.value).toBe(2)
    expect(dwell.progress.value).toEqual({})
  })

  it('keeps decaying progress during a short glance away and resumes without a new start delay', () => {
    const { dwell, onSelect, look } = setup()

    look(1, START_DELAY_MS + 400) // ~0.4 progress
    const before = dwell.progress.value[1]
    look(null, 100) // 5 frames away, within the grace period
    const during = dwell.progress.value[1]

    expect(during).toBeCloseTo(before - 0.1, 6)

    look(1, FRAME_MS) // back on the cell: fills again straight away
    expect(dwell.progress.value[1]).toBeGreaterThan(during)

    look(1, DWELL_MS)
    expect(onSelect).toHaveBeenCalledTimes(1)
  })

  it('drops progress once the gaze has been away longer than the grace period', () => {
    const { dwell, look } = setup()

    look(1, START_DELAY_MS + 440) // ~0.44 progress, more than the grace period can drain
    look(null, GRACE_MS) // still within grace on the last frame
    expect(dwell.progress.value[1]).toBeGreaterThan(0)

    look(null, 2 * FRAME_MS) // past the grace period
    expect(dwell.progress.value).toEqual({})

    look(1, START_DELAY_MS) // a new visit waits for the start delay again
    expect(dwell.progress.value).toEqual({})
  })

  it('keeps (but does not advance) progress under 50/50 jitter across a cell border', () => {
    const { dwell, onSelect, look } = setup()

    look(0, START_DELAY_MS + 200) // ~0.2
    for (let i = 0; i < 50; i += 1) {
      look(1, FRAME_MS)
      look(0, FRAME_MS)
    }

    // Each frame on cell 0 gains what the frame on cell 1 cost it: nothing is lost.
    expect(dwell.progress.value[0]).toBeCloseTo(0.2, 6)
    expect(dwell.gazeCell.value).toBe(0)
    expect(onSelect).not.toHaveBeenCalled()
  })

  it('still selects a cell the gaze is on two frames out of three', () => {
    const { onSelect, look } = setup()

    look(0, START_DELAY_MS)
    for (let i = 0; i < 200 && onSelect.mock.calls.length === 0; i += 1) {
      look(0, 2 * FRAME_MS)
      look(1, FRAME_MS)
    }

    expect(onSelect).toHaveBeenCalledTimes(1)
    expect(onSelect.mock.calls[0][0]).toBe(0)
  })

  it('ignores the gaze during the cooldown after a selection', () => {
    const { dwell, onSelect, look } = setup()

    look(0, START_DELAY_MS + DWELL_MS + FRAME_MS)
    expect(onSelect).toHaveBeenCalledTimes(1)
    expect(dwell.coolingDown.value).toBe(true)

    look(0, COOLDOWN_MS - 2 * FRAME_MS)
    expect(dwell.progress.value).toEqual({})
    expect(dwell.coolingDown.value).toBe(true)

    look(0, START_DELAY_MS + 4 * FRAME_MS)
    expect(dwell.coolingDown.value).toBe(false)
    expect(dwell.progress.value[0]).toBeGreaterThan(0)
    expect(onSelect).toHaveBeenCalledTimes(1)
  })

  it('caps a single frame step at 100 ms so a stalled tab cannot select', () => {
    const { dwell, onSelect } = setup()

    dwell.update(0, 0)
    dwell.update(0, 250) // start delay passed; step capped to 100 ms
    expect(dwell.progress.value[0]).toBeCloseTo(0.1, 6)

    dwell.update(0, 5_250) // 5 s stall counts as 100 ms
    expect(dwell.progress.value[0]).toBeCloseTo(0.2, 6)
    expect(onSelect).not.toHaveBeenCalled()
  })

  it('clears the "selected" highlight after its animation', () => {
    vi.useFakeTimers()
    const { dwell, look } = setup()

    look(4, START_DELAY_MS + DWELL_MS + FRAME_MS)
    expect(dwell.selectedCell.value).toBe(4)

    vi.advanceTimersByTime(600)
    expect(dwell.selectedCell.value).toBeNull()
  })

  it('reset() forgets progress and the gaze cell', () => {
    const { dwell, look } = setup()

    look(2, START_DELAY_MS + 200)
    dwell.reset()

    expect(dwell.progress.value).toEqual({})
    expect(dwell.gazeCell.value).toBeNull()
    expect(dwell.leadingProgress()).toBe(0)
  })

  it('markSelected() (click) starts the cooldown too', () => {
    const { dwell } = setup()

    dwell.markSelected(5)
    dwell.update(5, performance.now() + 10)

    expect(dwell.selectedCell.value).toBe(5)
    expect(dwell.coolingDown.value).toBe(true)
    expect(dwell.progress.value).toEqual({})
    dwell.dispose()
  })

  it('with a zero cooldown, does not report cooling down', () => {
    const { dwell, onSelect, look } = setup({ cooldownMs: 0 })

    look(0, START_DELAY_MS + DWELL_MS + FRAME_MS)

    expect(onSelect).toHaveBeenCalledTimes(1)
    expect(dwell.coolingDown.value).toBe(false)
  })
})
