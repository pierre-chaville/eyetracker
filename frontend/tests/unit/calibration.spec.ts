import { describe, expect, it, vi } from 'vitest'

import { applyAffineTransformation, parseCalibrationData } from '../../src/utils/calibration'
import type { CalibrationCoefficients } from '../../src/types/tracking'

// Same vectors as backend/tests/test_calibration_metrics.py: both sides must agree.
const COEFFS: CalibrationCoefficients = { a0: 1, a1: 2, a2: 3, b0: 4, b1: 5, b2: 6 }

describe('applyAffineTransformation', () => {
  it('computes the same linear map as the backend', () => {
    expect(applyAffineTransformation({ x: 10, y: 100 }, COEFFS)).toEqual({ x: 321, y: 654 })
  })

  it('returns the raw point when there is no calibration', () => {
    const raw = { x: 12, y: 34 }
    expect(applyAffineTransformation(raw, null)).toBe(raw)
  })

  it('is the identity with identity coefficients', () => {
    const identity = { a0: 0, a1: 1, a2: 0, b0: 0, b1: 0, b2: 1 }
    expect(applyAffineTransformation({ x: 640, y: 360 }, identity)).toEqual({ x: 640, y: 360 })
  })
})

describe('parseCalibrationData', () => {
  it('reads coefficients from a JSON string', () => {
    const user = { calibration: JSON.stringify({ affine_coefficients: COEFFS }) }
    expect(parseCalibrationData(user)).toEqual(COEFFS)
  })

  it('reads coefficients from an object', () => {
    expect(parseCalibrationData({ calibration: { affine_coefficients: COEFFS } })).toEqual(COEFFS)
  })

  it('returns null when there is no user, calibration or coefficients', () => {
    expect(parseCalibrationData(null)).toBeNull()
    expect(parseCalibrationData({})).toBeNull()
    expect(parseCalibrationData({ calibration: '' })).toBeNull()
    expect(parseCalibrationData({ calibration: '{}' })).toBeNull()
  })

  it('returns null and logs on invalid JSON', () => {
    const consoleError = vi.spyOn(console, 'error').mockImplementation(() => {})

    expect(parseCalibrationData({ calibration: '{not json' })).toBeNull()
    expect(consoleError).toHaveBeenCalledOnce()

    consoleError.mockRestore()
  })
})
