<template>
  <div>
    <div v-if="loading" class="py-4 text-sm text-gray-500 dark:text-gray-400">{{ $t('calibrationHistory.loading') }}</div>
    <div v-else-if="error" class="py-2 text-sm text-red-600 dark:text-red-400">{{ error }}</div>
    <p v-else-if="!calibrations.length" class="text-gray-400 dark:text-gray-500 italic">
      {{ $t('userDetail.notConfigured') }}
    </p>

    <div v-else class="overflow-x-auto">
      <table class="min-w-full text-sm">
        <thead>
          <tr class="text-left text-xs uppercase tracking-wide text-gray-500 dark:text-gray-400 border-b border-gray-200 dark:border-gray-700">
            <th class="py-2 pr-3">{{ $t('calibrationHistory.date') }}</th>
            <th class="py-2 pr-3">{{ $t('calibration.metrics.points') }}</th>
            <th class="py-2 pr-3" :title="$t('calibration.metrics.stabilityHelp')">{{ $t('calibration.metrics.stability') }}</th>
            <th class="py-2 pr-3" :title="$t('calibration.metrics.timeToFixationHelp')">{{ $t('calibration.metrics.timeToFixation') }}</th>
            <th class="py-2 pr-3" :title="$t('calibration.metrics.accuracyHelp')">{{ $t('calibrationHistory.lastTestAccuracy') }}</th>
            <th class="py-2"></th>
          </tr>
        </thead>
        <tbody>
          <template v-for="cal in calibrations" :key="cal.id">
            <tr class="border-b border-gray-100 dark:border-gray-700/60 align-top">
              <td class="py-2 pr-3 whitespace-nowrap text-gray-900 dark:text-white">
                {{ formatDate(cal.created_at, locale) }}
                <span
                  v-if="cal.is_active"
                  class="ml-2 px-2 py-0.5 rounded-full text-xs bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300"
                >{{ $t('calibrationHistory.active') }}</span>
                <span
                  v-if="cal.source === 'legacy'"
                  class="ml-2 px-2 py-0.5 rounded-full text-xs bg-gray-100 text-gray-600 dark:bg-gray-700 dark:text-gray-300"
                  :title="$t('calibrationHistory.legacyHelp')"
                >{{ $t('calibrationHistory.legacy') }}</span>
              </td>
              <td class="py-2 pr-3 text-gray-700 dark:text-gray-300">
                {{ cal.metrics?.points_completed ?? '—' }} / {{ cal.metrics?.points_total ?? '—' }}
              </td>
              <td class="py-2 pr-3 text-gray-700 dark:text-gray-300 whitespace-nowrap">
                {{ formatDistance(cal.metrics?.stability_median_px, cal.metrics?.stability_median_pct) }}
              </td>
              <td class="py-2 pr-3 text-gray-700 dark:text-gray-300 whitespace-nowrap">
                {{ formatDuration(cal.metrics?.time_to_fixation_median_ms) }}
                <span v-if="cal.metrics?.time_to_fixation_trend_ms != null" class="text-xs text-gray-500">
                  ({{ formatTrend(cal.metrics.time_to_fixation_trend_ms) }})
                </span>
              </td>
              <td class="py-2 pr-3 text-gray-700 dark:text-gray-300 whitespace-nowrap">
                <template v-if="cal.last_test?.metrics">
                  {{ formatDistance(cal.last_test.metrics.accuracy_median_px, cal.last_test.metrics.accuracy_median_pct) }}
                  <span class="text-xs text-gray-500">· {{ $t('calibrationHistory.testsCount', { count: cal.tests_count }) }}</span>
                </template>
                <span v-else class="text-gray-400">—</span>
              </td>
              <td class="py-2 text-right whitespace-nowrap space-x-2">
                <button
                  v-if="!cal.is_active && cal.affine_coefficients"
                  type="button"
                  @click="activate(cal.id)"
                  :disabled="busy"
                  class="px-2 py-1 rounded bg-primary-600 hover:bg-primary-700 text-white text-xs disabled:opacity-50"
                >{{ $t('calibrationHistory.use') }}</button>
                <button
                  type="button"
                  @click="toggleDetail(cal.id)"
                  class="px-2 py-1 rounded bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 text-gray-700 dark:text-gray-200 text-xs"
                >{{ expandedId === cal.id ? $t('calibrationHistory.hide') : $t('calibrationHistory.details') }}</button>
                <button
                  type="button"
                  @click="remove(cal)"
                  :disabled="busy"
                  class="px-2 py-1 rounded text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/30 text-xs disabled:opacity-50"
                >{{ $t('calibrationHistory.delete') }}</button>
              </td>
            </tr>

            <!-- Detail -->
            <tr v-if="expandedId === cal.id">
              <td colspan="6" class="pb-4 pt-1">
                <div v-if="!detail" class="text-sm text-gray-500">{{ $t('calibrationHistory.loading') }}</div>
                <div v-else class="rounded-lg bg-gray-50 dark:bg-gray-700/40 p-3 space-y-4">
                  <div class="flex flex-wrap gap-x-6 gap-y-1 text-xs text-gray-600 dark:text-gray-300">
                    <span>{{ $t('calibration.metrics.fitResidual') }}: {{ formatDistance(detail.metrics?.fit_residual_median_px, detail.metrics?.fit_residual_median_pct) }}</span>
                    <span>{{ $t('calibration.metrics.timeToComplete') }}: {{ formatDuration(detail.metrics?.time_to_complete_median_ms) }}</span>
                    <span v-if="detail.screen_width">{{ $t('calibrationHistory.screen') }}: {{ Math.round(detail.screen_width) }} × {{ Math.round(detail.screen_height ?? 0) }} px</span>
                    <button type="button" class="underline hover:text-gray-900 dark:hover:text-white" @click="exportJson(detail)">
                      {{ $t('calibrationHistory.export') }}
                    </button>
                  </div>

                  <!-- Per point -->
                  <table v-if="detail.points?.length" class="min-w-full text-xs">
                    <thead>
                      <tr class="text-left text-gray-500 dark:text-gray-400">
                        <th class="pr-3 py-1">{{ $t('calibrationHistory.point') }}</th>
                        <th class="pr-3 py-1">{{ $t('calibration.metrics.timeToFixation') }}</th>
                        <th class="pr-3 py-1">{{ $t('calibration.metrics.timeToComplete') }}</th>
                        <th class="pr-3 py-1">{{ $t('calibrationHistory.attempts') }}</th>
                        <th class="pr-3 py-1">{{ $t('calibration.metrics.stability') }}</th>
                        <th class="pr-3 py-1">{{ $t('calibrationHistory.offset') }}</th>
                        <th class="py-1">{{ $t('calibrationHistory.samples') }}</th>
                      </tr>
                    </thead>
                    <tbody class="text-gray-700 dark:text-gray-300">
                      <tr v-for="(p, i) in detail.points" :key="i">
                        <td class="pr-3 py-0.5">{{ p.position?.label ?? i + 1 }}</td>
                        <template v-if="p.skipped">
                          <td class="pr-3 py-0.5">{{ formatDuration(p.time_to_fixation_ms) }}</td>
                          <td colspan="5" class="py-0.5 italic text-gray-400">{{ $t('calibration.skipped') }}</td>
                        </template>
                        <template v-else>
                          <td class="pr-3 py-0.5">{{ formatDuration(p.time_to_fixation_ms) }}</td>
                          <td class="pr-3 py-0.5">{{ formatDuration(p.time_to_complete_ms) }}</td>
                          <td class="pr-3 py-0.5">{{ p.attempts ?? '—' }}</td>
                          <td class="pr-3 py-0.5">{{ formatDistance(p.result?.gaze_spread_diameter, pct(p.result?.gaze_spread_diameter, detail.screen_height)) }}</td>
                          <td class="pr-3 py-0.5">
                            <template v-if="p.result">{{ Math.round(-p.result.offsetX) }}, {{ Math.round(-p.result.offsetY) }} px</template>
                            <template v-else>—</template>
                          </td>
                          <td class="py-0.5">{{ p.samples?.length || p.result?.sampleCount || '—' }}</td>
                        </template>
                      </tr>
                    </tbody>
                  </table>

                  <!-- Tests -->
                  <div>
                    <h4 class="text-xs font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400 mb-1">
                      {{ $t('calibrationHistory.tests') }}
                    </h4>
                    <p v-if="!detail.tests.length" class="text-xs italic text-gray-400">{{ $t('calibrationHistory.noTests') }}</p>
                    <table v-else class="min-w-full text-xs">
                      <thead>
                        <tr class="text-left text-gray-500 dark:text-gray-400">
                          <th class="pr-3 py-1">{{ $t('calibrationHistory.date') }}</th>
                          <th class="pr-3 py-1">{{ $t('calibration.metrics.accuracy') }}</th>
                          <th class="pr-3 py-1">{{ $t('calibrationHistory.maxError') }}</th>
                          <th class="pr-3 py-1">{{ $t('calibration.metrics.stability') }}</th>
                          <th class="pr-3 py-1">{{ $t('calibration.metrics.timeToFixation') }}</th>
                          <th class="pr-3 py-1">{{ $t('calibration.metrics.points') }}</th>
                          <th class="py-1"></th>
                        </tr>
                      </thead>
                      <tbody class="text-gray-700 dark:text-gray-300">
                        <tr v-for="test in detail.tests" :key="test.id">
                          <td class="pr-3 py-0.5 whitespace-nowrap">{{ formatDate(test.created_at, locale) }}</td>
                          <td class="pr-3 py-0.5 font-semibold">{{ formatDistance(test.metrics?.accuracy_median_px, test.metrics?.accuracy_median_pct) }}</td>
                          <td class="pr-3 py-0.5">{{ formatDistance(test.metrics?.accuracy_max_px, test.metrics?.accuracy_max_pct) }}</td>
                          <td class="pr-3 py-0.5">{{ formatDistance(test.metrics?.stability_median_px, test.metrics?.stability_median_pct) }}</td>
                          <td class="pr-3 py-0.5">
                            {{ formatDuration(test.metrics?.time_to_fixation_median_ms) }}
                            <span v-if="test.metrics?.time_to_fixation_trend_ms != null" class="text-gray-500">({{ formatTrend(test.metrics.time_to_fixation_trend_ms) }})</span>
                          </td>
                          <td class="pr-3 py-0.5">{{ test.metrics?.points_completed ?? '—' }} / {{ test.metrics?.points_total ?? '—' }}</td>
                          <td class="py-0.5 text-right">
                            <button
                              type="button"
                              @click="removeTest(test.id)"
                              :disabled="busy"
                              class="text-red-600 dark:text-red-400 hover:underline disabled:opacity-50"
                            >{{ $t('calibrationHistory.delete') }}</button>
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
      <p class="mt-2 text-xs text-gray-500 dark:text-gray-400">{{ $t('calibrationHistory.metricsHelp') }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { calibrationAPI } from '../services/api';
import { formatDate, formatDistance, formatDuration, formatTrend } from '../utils/calibrationFormat';
import type { CalibrationDetail, CalibrationSummary } from '../types/api';

const props = defineProps<{ userId: number }>();
const emit = defineEmits<{ (e: 'changed'): void }>();

const { t, locale } = useI18n();

const calibrations = ref<CalibrationSummary[]>([]);
const loading = ref(false);
const busy = ref(false);
const error = ref<string | null>(null);
const expandedId = ref<number | null>(null);
const detail = ref<CalibrationDetail | null>(null);

const pct = (px?: number | null, h?: number | null) => (px != null && h ? (px / h) * 100 : null);

const load = async () => {
  loading.value = true;
  error.value = null;
  try {
    calibrations.value = await calibrationAPI.listForUser(props.userId);
  } catch (err) {
    error.value = err instanceof Error ? err.message : t('calibrationHistory.loadError');
  } finally {
    loading.value = false;
  }
};

const loadDetail = async (id: number) => {
  detail.value = null;
  try {
    detail.value = await calibrationAPI.get(id);
  } catch (err) {
    error.value = err instanceof Error ? err.message : t('calibrationHistory.loadError');
  }
};

const toggleDetail = async (id: number) => {
  if (expandedId.value === id) {
    expandedId.value = null;
    detail.value = null;
    return;
  }
  expandedId.value = id;
  await loadDetail(id);
};

const run = async (action: () => Promise<unknown>) => {
  busy.value = true;
  error.value = null;
  try {
    await action();
    await load();
    if (expandedId.value !== null) {
      if (calibrations.value.some((c) => c.id === expandedId.value)) {
        await loadDetail(expandedId.value);
      } else {
        expandedId.value = null;
        detail.value = null;
      }
    }
    emit('changed');
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    busy.value = false;
  }
};

const activate = (id: number) => run(() => calibrationAPI.activate(id));

const remove = (cal: CalibrationSummary) => {
  const message = cal.is_active ? t('calibrationHistory.deleteActiveConfirm') : t('calibrationHistory.deleteConfirm');
  if (!window.confirm(message)) return;
  void run(() => calibrationAPI.delete(cal.id));
};

const removeTest = (testId: number) => {
  if (!window.confirm(t('calibrationHistory.deleteTestConfirm'))) return;
  void run(() => calibrationAPI.deleteTest(testId));
};

const exportJson = (cal: CalibrationDetail) => {
  const blob = new Blob([JSON.stringify(cal, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  const stamp = (cal.created_at ?? '').replace(/[:.]/g, '-').slice(0, 19);
  a.href = url;
  a.download = `calibration-${cal.user_id}-${cal.id}-${stamp}.json`;
  a.click();
  URL.revokeObjectURL(url);
};

watch(() => props.userId, () => {
  expandedId.value = null;
  detail.value = null;
  void load();
}, { immediate: true });

defineExpose({ reload: load });
</script>
