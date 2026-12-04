<template>
  <!-- Dwell progress: fills the whole cell (visible in peripheral vision) -->
  <span
    v-if="feedback === 'fill_bottom' && progress > 0"
    aria-hidden="true"
    data-testid="dwell-fill"
    class="absolute inset-x-0 bottom-0 pointer-events-none bg-primary-400/45 dark:bg-primary-500/45"
    :style="{ height: `${progress * 100}%` }"
  />
  <span
    v-else-if="feedback === 'fill_center' && progress > 0"
    aria-hidden="true"
    data-testid="dwell-fill"
    class="absolute inset-0 pointer-events-none bg-primary-400/45 dark:bg-primary-500/45"
    :style="{ clipPath: `circle(${progress * 71}% at 50% 50%)` }"
  />
</template>

<script setup lang="ts">
import type { DwellFeedback } from '../utils/dwellCell'

interface Props {
  feedback: DwellFeedback
  /** 0 to 1. */
  progress: number
}

defineProps<Props>()
</script>
