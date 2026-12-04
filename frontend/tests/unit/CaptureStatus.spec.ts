// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import CaptureStatusIndicator from '../../src/components/CaptureStatusIndicator.vue'
import CaregiverTranscript from '../../src/components/CaregiverTranscript.vue'
import type { CaptureStatus } from '../../src/composables/useCaptureStatus'
import { createTestI18n } from './helpers/i18n'

function indicator(props: InstanceType<typeof CaptureStatusIndicator>['$props'], locale: 'en' | 'fr' = 'en') {
  return mount(CaptureStatusIndicator, { props, global: { plugins: [createTestI18n(locale)] } })
}

describe('CaptureStatusIndicator', () => {
  it.each<[CaptureStatus, string]>([
    ['paused', 'Microphone off'],
    ['listening', 'Listening — speak when ready'],
    ['speech', 'Hearing you…'],
    ['processing', 'Thinking of answers…'],
    ['ready', 'New answers ready'],
  ])('announces the %s state in a live region', (status, label) => {
    const live = indicator({ status }).get('[role="status"]')

    expect(live.text()).toBe(label)
    expect(live.attributes('aria-live')).toBe('polite')
  })

  it('says why the microphone is paused', () => {
    expect(indicator({ status: 'paused', pausedReason: 'speaking_aloud' }).text()).toContain(
      'Microphone paused while the voice speaks',
    )
    expect(indicator({ status: 'paused', pausedReason: 'disconnected' }, 'fr').text()).toContain(
      'Micro non connecté',
    )
  })

  it('gives each state its own colours', () => {
    const boxes = (['paused', 'listening', 'speech', 'processing', 'ready'] as const).map(
      (status) => indicator({ status }).get('[data-capture-status]').classes().join(' '),
    )

    expect(new Set(boxes).size).toBe(5)
    expect(boxes[2]).toContain('bg-orange-500')
  })

  it('crosses out the microphone only when paused', () => {
    expect(indicator({ status: 'paused' }).find('span.rotate-45').exists()).toBe(true)
    expect(indicator({ status: 'listening' }).find('span.rotate-45').exists()).toBe(false)
  })

  it('lights the level meter with the voice, while listening or hearing speech', () => {
    const lit = (level: number) =>
      indicator({ status: 'speech', level }).findAll('[data-lit="true"]').length

    expect(lit(0.1)).toBe(0) // room noise
    expect(lit(0.45)).toBe(4)
    expect(lit(0.9)).toBe(8)
    expect(indicator({ status: 'listening', level: 0.5 }).find('[data-testid="level-meter"]').exists()).toBe(true)
    expect(indicator({ status: 'paused', level: 0.5 }).find('[data-testid="level-meter"]').exists()).toBe(false)
    expect(indicator({ status: 'processing', level: 0.5 }).find('[data-testid="level-meter"]').exists()).toBe(false)
  })

  it('shows the silence countdown only while it runs', () => {
    expect(indicator({ status: 'speech' }).find('[data-testid="silence-countdown"]').exists()).toBe(false)

    const bar = indicator({ status: 'speech', silenceRemaining: 0.25 }).get('[data-testid="silence-countdown"] > div')

    expect(bar.attributes('style')).toContain('width: 25%')
  })
})

describe('CaregiverTranscript', () => {
  function transcript(history: string[], partial = '') {
    return mount(CaregiverTranscript, {
      props: { history, partial },
      global: { plugins: [createTestI18n()] },
    })
  }

  it('shows nothing before the caregiver has spoken', () => {
    expect(transcript([]).find('section').exists()).toBe(false)
  })

  it('shows the words as they are spoken, under the earlier sentences', () => {
    const wrapper = transcript(['Bonjour.'], 'tu veux')

    expect(wrapper.get('[data-testid="transcript-live"]').text()).toBe('tu veux…')
    expect(wrapper.get('[data-testid="transcript-history"]').text()).toBe('Bonjour.')
    expect(wrapper.find('[data-testid="transcript-latest"]').exists()).toBe(false)
  })

  it('highlights the latest sentence and keeps the history above it', () => {
    const wrapper = transcript(['Bonjour.', 'Tu as faim ?', 'Tu veux boire ?'])

    const latest = wrapper.get('[data-testid="transcript-latest"]')
    expect(latest.text()).toBe('Tu veux boire ?')
    expect(latest.attributes('aria-live')).toBe('polite')
    expect(latest.classes()).toContain('text-2xl')
    // Newest first in the DOM, displayed bottom-up by flex-col-reverse
    expect(wrapper.findAll('[data-testid="transcript-history"] p').map((p) => p.text())).toEqual([
      'Tu as faim ?',
      'Bonjour.',
    ])
  })
})
