<template>
  <!-- The live region stays in the DOM so screen readers announce the message when it appears. -->
  <div role="status" aria-live="polite">
    <div
      v-if="status === 'reconnecting'"
      class="fixed top-4 left-1/2 -translate-x-1/2 z-50 flex items-center gap-3 px-5 py-3 text-base font-medium text-amber-900 bg-amber-100 border border-amber-300 rounded-xl shadow-lg pointer-events-none dark:text-amber-100 dark:bg-amber-900 dark:border-amber-700"
    >
      <span aria-hidden="true" class="w-3 h-3 rounded-full bg-amber-500 animate-pulse"></span>
      {{ t('eyeTracking.connectionLost') }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { WSConnectionStatus } from '../services/ws'

interface Props {
  status: WSConnectionStatus
}

defineProps<Props>()

const { t } = useI18n()
</script>
