<template>
  <div class="flex items-center gap-2" role="status" aria-live="polite">
    <span aria-hidden="true" :class="['w-3 h-3 rounded-full', STYLES[status].dot]"></span>
    <span class="text-sm font-medium text-gray-700 dark:text-gray-300">
      {{ t(STYLES[status].labelKey) }}
    </span>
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

/** Dot colour and label per state; amber = not usable yet, but recovering on its own. */
const STYLES: Record<WSConnectionStatus, { dot: string; labelKey: string }> = {
  connected: { dot: 'bg-green-500 animate-pulse', labelKey: 'common.connected' },
  connecting: { dot: 'bg-amber-500 animate-pulse', labelKey: 'common.connecting' },
  reconnecting: { dot: 'bg-amber-500 animate-pulse', labelKey: 'common.reconnecting' },
  disconnected: { dot: 'bg-red-500', labelKey: 'common.disconnected' },
}
</script>
