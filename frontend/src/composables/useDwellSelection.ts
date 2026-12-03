import { readonly, ref, shallowRef, type Ref } from 'vue'

export interface DwellSelectionOptions {
  /** Time the gaze must stay on a cell to select it (ms). */
  dwellMs: Ref<number>
  /**
   * When the gaze leaves a cell for less than this (ms), its progress decreases gradually
   * instead of resetting; after it, the progress is dropped.
   */
  graceMs: Ref<number>
  /** No progress and no selection during this time after a selection (ms). */
  cooldownMs: Ref<number>
  /**
   * The gaze must stay this long on a cell before it starts filling (ms), so scanning
   * across the cells to read them does not start them one after another.
   */
  startDelayMs: Ref<number>
  /** Called when a cell's progress reaches 100 %. */
  onSelect: (cell: number, dwellMs: number) => void
}

/** Longest frame step taken into account (a stalled tab must not jump to 100 %). */
const MAX_STEP_MS = 100

/**
 * Gaze dwell selection with tolerance for unstable gaze.
 *
 * Call `update(cellUnderGaze)` on every frame. A cell starts filling once the gaze has
 * stayed on it for the start delay. Each cell keeps its own progress (0–1):
 * the cell under the gaze fills at 1/dwellMs per ms; a cell the gaze has just left
 * empties at the same rate during the grace period, then resets. So a short glance away
 * (or jitter across a cell border) costs a little progress instead of all of it.
 */
export function useDwellSelection(options: DwellSelectionOptions) {
  /** Progress per cell number, 0–1 (only cells with progress > 0 are present). */
  const progress = shallowRef<Readonly<Record<number, number>>>({})
  /** Cell currently under the gaze (immediate highlight). */
  const gazeCell = ref<number | null>(null)
  /** Cell just selected (for the "pop" animation). */
  const selectedCell = ref<number | null>(null)
  const coolingDown = ref(false)

  const lastSeenAt = new Map<number, number>()
  const startedAt = new Map<number, number>()
  let lastTick: number | null = null
  let cooldownUntil = 0
  let selectedTimer: ReturnType<typeof setTimeout> | null = null

  function clearProgress(): void {
    if (Object.keys(progress.value).length) progress.value = {}
    lastSeenAt.clear()
    startedAt.clear()
  }

  function update(cell: number | null, now: number = performance.now()): void {
    const step = lastTick === null ? 0 : Math.min(now - lastTick, MAX_STEP_MS)
    lastTick = now
    if (gazeCell.value !== cell) gazeCell.value = cell

    if (now < cooldownUntil) {
      clearProgress()
      return
    }
    if (coolingDown.value) coolingDown.value = false

    const rate = step / Math.max(options.dwellMs.value, 1)
    const next: Record<number, number> = {}

    // Cells the gaze is not on: decay during the grace period, then drop.
    for (const [key, value] of Object.entries(progress.value)) {
      const other = Number(key)
      if (other === cell) continue
      const seen = lastSeenAt.get(other) ?? 0
      const decayed = value - rate
      if (now - seen <= options.graceMs.value && decayed > 0) {
        next[other] = decayed
      } else {
        lastSeenAt.delete(other)
        startedAt.delete(other)
      }
    }
    // Cells looked at too briefly to start filling: forget them after the grace period.
    for (const [other, seen] of lastSeenAt) {
      if (other !== cell && !(other in next) && now - seen > options.graceMs.value) {
        lastSeenAt.delete(other)
        startedAt.delete(other)
      }
    }

    if (cell !== null) {
      const current = progress.value[cell] ?? 0
      const lastSeen = lastSeenAt.get(cell)
      // New visit (or back after more than the grace period): the start delay begins.
      // A short flicker out of the cell does not restart it.
      if (current === 0 && (lastSeen === undefined || now - lastSeen > options.graceMs.value)) {
        startedAt.set(cell, now)
      }
      lastSeenAt.set(cell, now)
      const enteredAt = startedAt.get(cell) ?? now
      if (current === 0 && now - enteredAt < options.startDelayMs.value) {
        // Highlighted already, but not filling yet.
        progress.value = next
        return
      }
      const filled = current + rate
      if (filled >= 1) {
        const dwellMs = Math.round(now - (startedAt.get(cell) ?? now))
        select(cell, now)
        options.onSelect(cell, dwellMs)
        return
      }
      next[cell] = filled
    }

    progress.value = next
  }

  function select(cell: number, now: number): void {
    clearProgress()
    cooldownUntil = now + options.cooldownMs.value
    coolingDown.value = options.cooldownMs.value > 0
    selectedCell.value = cell
    if (selectedTimer) clearTimeout(selectedTimer)
    selectedTimer = setTimeout(() => {
      selectedCell.value = null
      selectedTimer = null
    }, 600)
  }

  /** Forget all progress and the gaze cell (e.g. while new choices are loading). */
  function reset(): void {
    clearProgress()
    gazeCell.value = null
    lastTick = null
  }

  /** Mark a selection made another way (click), so the cooldown and animation apply too. */
  function markSelected(cell: number): void {
    select(cell, performance.now())
  }

  function dispose(): void {
    if (selectedTimer) clearTimeout(selectedTimer)
    selectedTimer = null
  }

  /** Progress of the cell under the gaze, or of the most advanced cell (for the gaze ring). */
  function leadingProgress(): number {
    const values = progress.value
    if (gazeCell.value !== null && values[gazeCell.value]) return values[gazeCell.value]
    return Math.max(0, ...Object.values(values))
  }

  return {
    progress: readonly(progress),
    gazeCell: readonly(gazeCell),
    selectedCell: readonly(selectedCell),
    coolingDown: readonly(coolingDown),
    update,
    reset,
    markSelected,
    leadingProgress,
    dispose,
  }
}
