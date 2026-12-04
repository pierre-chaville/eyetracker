/** How dwell progress is shown on a gaze-selectable cell (Setup > Eye tracking). */
export type DwellFeedback = 'fill_bottom' | 'fill_center' | 'ring'

export const DWELL_FEEDBACKS: readonly DwellFeedback[] = ['fill_bottom', 'fill_center', 'ring']

export function isDwellFeedback(value: unknown): value is DwellFeedback {
  return typeof value === 'string' && (DWELL_FEEDBACKS as readonly string[]).includes(value)
}

export interface DwellCellState {
  /** Just selected: green flash + pop. */
  selected: boolean
  /** The gaze is on the cell. */
  highlighted: boolean
  /** The grid waits (caregiver speaking, new choices loading): greyed out, not selectable. */
  locked: boolean
}

/** Border, background and animation classes of a gaze-selectable cell (both grids). */
export function dwellCellClasses({ selected, highlighted, locked }: DwellCellState): string {
  if (selected) {
    return 'border-4 border-green-500 bg-green-100 dark:bg-green-800/60 ring-8 ring-green-400/70 animate-selection-pop'
  }
  if (locked) {
    return 'border-4 border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 opacity-40 grayscale cursor-not-allowed'
  }
  if (highlighted) {
    return 'border-4 border-primary-600 dark:border-primary-400 bg-primary-50 dark:bg-primary-900/40 ring-4 ring-primary-300 dark:ring-primary-700 cursor-pointer'
  }
  return 'border-4 border-primary-400 dark:border-primary-500 bg-white dark:bg-gray-700 hover:bg-primary-50 dark:hover:bg-primary-900/20 hover:border-primary-500 dark:hover:border-primary-400 cursor-pointer'
}
