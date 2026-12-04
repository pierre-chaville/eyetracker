<template>
  <section
    v-if="current"
    :aria-label="t('communicate.capture.caregiverSaid')"
    :class="['flex flex-col w-full min-h-0 gap-1', compact ? 'text-left' : 'text-center']"
  >
    <!-- Earlier sentences: small, scrollable, newest at the bottom (column-reverse keeps it scrolled down) -->
    <div
      v-if="previous.length > 0"
      data-testid="transcript-history"
      :class="[
        'flex flex-col-reverse min-h-0 overflow-y-auto text-sm text-gray-500 dark:text-gray-400',
        compact ? 'max-h-5' : 'max-h-16',
      ]"
    >
      <p v-for="(line, index) in previousNewestFirst" :key="previous.length - index" class="break-words">
        {{ line }}
      </p>
    </div>

    <!-- Words appearing as they are spoken -->
    <p
      v-if="isLive"
      data-testid="transcript-live"
      aria-hidden="true"
      :class="['break-words font-semibold text-orange-700 dark:text-orange-300', compact ? 'text-xl' : 'text-2xl']"
    >
      {{ current }}<span class="animate-pulse">…</span>
    </p>
    <!-- Last finished sentence: prominent -->
    <p
      v-else
      data-testid="transcript-latest"
      aria-live="polite"
      :class="['break-words font-semibold text-gray-900 dark:text-white', compact ? 'text-xl' : 'text-2xl']"
    >
      {{ current }}
    </p>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

interface Props {
  /** Finished sentences, oldest first. */
  history: readonly string[]
  /** Words of the sentence being spoken ('' when none). */
  partial?: string
  /** Smaller, left-aligned, one line of history (keyboard top bar). */
  compact?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  partial: '',
  compact: false,
})

const { t } = useI18n()

const isLive = computed(() => props.partial.trim().length > 0)

const current = computed(() =>
  isLive.value ? props.partial.trim() : (props.history[props.history.length - 1] ?? ''),
)

/** Sentences above the current one (all of them while a new one is being spoken). */
const previous = computed(() => (isLive.value ? props.history : props.history.slice(0, -1)))

const previousNewestFirst = computed(() => [...previous.value].reverse())
</script>
