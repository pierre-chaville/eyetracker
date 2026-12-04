<template>
  <div
    :data-capture-status="status"
    :class="[
      'flex flex-col w-full gap-1.5 px-3 py-2 rounded-lg border-2 transition-colors duration-200',
      appearance.box,
    ]"
  >
    <div class="flex items-center gap-3 min-w-0">
      <!-- Icon -->
      <span aria-hidden="true" class="relative shrink-0 w-7 h-7">
        <svg
          v-if="status === 'processing'"
          class="w-7 h-7 animate-spin"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
        >
          <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
          <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
        </svg>
        <CheckCircleIcon v-else-if="status === 'ready'" class="w-7 h-7" />
        <MicrophoneSolidIcon v-else-if="status === 'speech'" class="w-7 h-7 animate-pulse" />
        <template v-else>
          <MicrophoneIcon class="w-7 h-7" />
          <!-- Crossed out while the microphone is off or paused -->
          <span
            v-if="status === 'paused'"
            class="absolute left-1/2 top-0 w-0.5 h-full rounded bg-current rotate-45 -translate-x-1/2"
          />
        </template>
      </span>

      <!-- Label (announced when the state changes) -->
      <span role="status" aria-live="polite" class="flex-1 min-w-0 truncate text-lg font-semibold">
        {{ label }}
      </span>

      <!-- Level meter: moves with the voice, so a silent meter means the microphone hears nothing -->
      <span
        v-if="showMeter"
        aria-hidden="true"
        data-testid="level-meter"
        class="flex items-end shrink-0 gap-0.5 h-6"
      >
        <span
          v-for="(height, index) in BAR_HEIGHTS"
          :key="index"
          :data-lit="index < litBars"
          :class="[
            'w-1.5 rounded-sm transition-colors duration-100',
            height,
            index < litBars ? appearance.barOn : appearance.barOff,
          ]"
        />
      </span>
    </div>

    <!-- Silence countdown before the sentence is finalized -->
    <div
      v-if="silenceRemaining !== null"
      data-testid="silence-countdown"
      :title="t('communicate.capture.silenceCountdown')"
      aria-hidden="true"
      class="w-full h-1.5 overflow-hidden rounded-full bg-orange-300"
    >
      <div
        class="h-full rounded-full bg-gray-900 transition-[width] duration-100 ease-linear"
        :style="{ width: `${silenceRemaining * 100}%` }"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { CheckCircleIcon, MicrophoneIcon } from '@heroicons/vue/24/outline'
import { MicrophoneIcon as MicrophoneSolidIcon } from '@heroicons/vue/24/solid'

import type { CaptureStatus, CapturePausedReason } from '../composables/useCaptureStatus'

interface Props {
  status: CaptureStatus
  pausedReason?: CapturePausedReason | null
  /** Microphone loudness, 0 to 1. */
  level?: number
  /** Share of the silence window left (1 → 0), or null when no countdown runs. */
  silenceRemaining?: number | null
}

const props = withDefaults(defineProps<Props>(), {
  pausedReason: null,
  level: 0,
  silenceRemaining: null,
})

const { t } = useI18n()

const BAR_HEIGHTS = ['h-1.5', 'h-2', 'h-2.5', 'h-3', 'h-3.5', 'h-4', 'h-5', 'h-6'] as const
/** Room noise sits below this level: the meter starts above it so that only a voice fills it. */
const METER_FLOOR = 0.15
const METER_SPAN = 0.6

const litBars = computed(() => {
  const share = (props.level - METER_FLOOR) / METER_SPAN
  return Math.round(Math.min(1, Math.max(0, share)) * BAR_HEIGHTS.length)
})

const showMeter = computed(() => props.status === 'listening' || props.status === 'speech')

const APPEARANCE: Record<CaptureStatus, { box: string; barOn: string; barOff: string }> = {
  paused: {
    box: 'border-gray-300 bg-gray-100 text-gray-600 dark:border-gray-600 dark:bg-gray-700 dark:text-gray-300',
    barOn: '',
    barOff: '',
  },
  listening: {
    box: 'border-gray-300 bg-transparent text-gray-700 dark:border-gray-500 dark:text-gray-200',
    barOn: 'bg-primary-600 dark:bg-primary-400',
    barOff: 'bg-gray-300 dark:bg-gray-600',
  },
  speech: {
    box: 'border-orange-500 bg-orange-500 text-gray-950',
    barOn: 'bg-gray-950',
    barOff: 'bg-orange-300',
  },
  processing: {
    box: 'border-primary-500 bg-primary-50 text-primary-800 dark:bg-primary-900/40 dark:text-primary-100',
    barOn: '',
    barOff: '',
  },
  ready: {
    box: 'border-green-600 bg-green-50 text-green-800 dark:bg-green-900/40 dark:text-green-100',
    barOn: '',
    barOff: '',
  },
}

const appearance = computed(() => APPEARANCE[props.status])

const label = computed(() => {
  switch (props.status) {
    case 'paused':
      if (props.pausedReason === 'disconnected') return t('communicate.capture.pausedDisconnected')
      if (props.pausedReason === 'speaking_aloud') return t('communicate.capture.pausedSpeakingAloud')
      return t('communicate.capture.paused')
    case 'listening':
      return t('communicate.capture.listening')
    case 'speech':
      return t('communicate.capture.speech')
    case 'processing':
      return t('communicate.capture.processing')
    case 'ready':
      return t('communicate.capture.ready')
  }
  return ''
})
</script>
