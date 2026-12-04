<template>
  <!-- Dwell ring around the gaze point (option "ring") -->
  <svg
    v-if="point && progress > 0"
    aria-hidden="true"
    data-testid="dwell-ring"
    class="fixed z-50 w-24 h-24 -translate-x-1/2 -translate-y-1/2 pointer-events-none transition-[left,top] duration-75 ease-linear"
    :style="{ left: `${point.x}px`, top: `${point.y}px` }"
    viewBox="0 0 100 100"
  >
    <circle cx="50" cy="50" r="40" fill="none" stroke-width="10" class="stroke-white/40 dark:stroke-gray-900/40" />
    <circle
      cx="50"
      cy="50"
      r="40"
      fill="none"
      stroke-width="10"
      stroke-linecap="round"
      class="stroke-primary-500"
      pathLength="100"
      :stroke-dasharray="`${progress * 100} 100`"
      transform="rotate(-90 50 50)"
    />
  </svg>
</template>

<script setup lang="ts">
interface Props {
  point: { x: number; y: number } | null
  /** 0 to 1. */
  progress: number
}

defineProps<Props>()
</script>
