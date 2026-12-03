<template>
  <div
    :class="[
      'min-h-screen relative overflow-hidden',
      isRunning ? 'bg-slate-900' : 'bg-gray-50 dark:bg-gray-900',
    ]"
  >
    <!-- Header (hidden during calibration / test) -->
    <header
      v-if="!isRunning && !review"
      class="bg-white dark:bg-gray-800 shadow-lg z-10 relative border-b border-gray-200 dark:border-gray-700"
    >
      <div class="px-4 sm:px-6 lg:px-8 py-4">
        <div class="flex items-center justify-between">
          <h1 class="text-2xl font-bold text-gray-900 dark:text-white">{{ $t('calibration.title') }}</h1>
          <div v-if="selectedUser" class="text-sm text-gray-600 dark:text-gray-400">
            {{ $t('calibration.user') }}: {{ selectedUser.name }}
          </div>
        </div>
      </div>
    </header>

    <!-- Calibration Area -->
    <div :class="['relative w-full', isRunning || review ? 'h-screen' : 'h-[calc(100vh-80px)]']">
      <!-- Start screen -->
      <div
        v-if="!isRunning && !review"
        class="absolute inset-0 flex flex-col items-center justify-center gap-4 px-4"
      >
        <div class="flex flex-wrap items-center justify-center gap-4">
          <button
            @click="startRun('calibration')"
            :disabled="!canStart"
            :class="[
              'px-12 py-6 rounded-xl font-semibold text-xl transition-all duration-200',
              !canStart
                ? 'bg-gray-400 dark:bg-gray-600 text-gray-200 cursor-not-allowed'
                : 'bg-primary-600 hover:bg-primary-700 text-white shadow-lg hover:shadow-xl'
            ]"
          >
            {{ $t('calibration.start') }}
          </button>
          <button
            @click="startRun('test')"
            :disabled="!canStart || !activeCalibration"
            :class="[
              'px-10 py-6 rounded-xl font-semibold text-xl transition-all duration-200 border-2',
              !canStart || !activeCalibration
                ? 'border-gray-300 dark:border-gray-600 text-gray-400 dark:text-gray-500 cursor-not-allowed'
                : 'border-primary-600 text-primary-700 dark:text-primary-300 hover:bg-primary-50 dark:hover:bg-primary-900/30'
            ]"
          >
            {{ $t('calibration.test') }}
          </button>
        </div>

        <p v-if="activeCalibration" class="text-sm text-gray-600 dark:text-gray-400 text-center">
          {{ $t('calibration.activeCalibration', { date: formatDate(activeCalibration.created_at, locale) }) }}
          <template v-if="activeCalibration.last_test?.metrics">
            · {{ $t('calibration.metrics.accuracy') }} {{ formatDistance(activeCalibration.last_test.metrics.accuracy_median_px, activeCalibration.last_test.metrics.accuracy_median_pct) }}
          </template>
        </p>
        <p v-else-if="selectedUser" class="text-sm text-gray-500 dark:text-gray-400">
          {{ $t('calibration.noActiveCalibration') }}
        </p>

        <div v-if="!isConnected" role="status" aria-live="polite">
          <span v-if="connectionStatus === 'reconnecting'" class="text-amber-700 dark:text-amber-300 text-sm">
            {{ $t('eyeTracking.connectionLost') }}
          </span>
          <span v-else class="text-red-600 dark:text-red-400 text-sm">
            {{ $t('calibration.notConnected') }}
          </span>
        </div>
        <div v-if="!selectedUser" class="text-red-600 dark:text-red-400 text-sm">
          {{ $t('calibration.noUserSelected') }}
        </div>
        <div v-if="statusMessage" class="max-w-lg text-center text-amber-700 dark:text-amber-300 text-sm">
          {{ statusMessage }}
        </div>
      </div>

      <!-- Target (flower attractor → shrinking disk + donut → reward) -->
      <template v-if="isRunning && currentPosition !== null">
        <!-- Caregiver/debug: detection zone around the TRUE target + gaze used for detection -->
        <template v-if="settings.show_debug_overlay">
          <div
            v-if="phase !== 'travel'"
            class="absolute rounded-full border-2 border-dashed border-blue-400/70 bg-blue-400/5 -translate-x-1/2 -translate-y-1/2 pointer-events-none z-40"
            :style="{
              left: `${runPositions[currentPosition].x}px`,
              top: `${runPositions[currentPosition].y}px`,
              width: `${pixelSizes.detectionRadius * 2}px`,
              height: `${pixelSizes.detectionRadius * 2}px`,
            }"
          />
          <div
            v-if="debugGaze"
            class="absolute w-3 h-3 rounded-full bg-green-400 -translate-x-1/2 -translate-y-1/2 pointer-events-none z-[45]"
            :style="{ left: `${debugGaze.x}px`, top: `${debugGaze.y}px` }"
          />
          <div class="absolute top-3 left-3 text-xs text-slate-300 font-mono pointer-events-none z-[45]">
            {{ runMode }} · {{ currentPosition + 1 }}/{{ runPositions.length }} · {{ phase }} · {{ completedCount }} ✓
          </div>
        </template>

        <div
          class="absolute pointer-events-none z-50"
          :style="{ left: `${targetPos.x}px`, top: `${targetPos.y}px` }"
        >
          <CalibrationTarget
            :phase="phase"
            :diameter="targetDiameter"
            :ring-diameter="pixelSizes.ringDiameter"
            :reward-diameter="pixelSizes.rewardDiameter"
            :progress="donutProgress"
            :flower-opacity="flowerOpacity"
            :variant="attractVariant"
          />
        </div>

        <!-- Offered after the skip delay (caregiver action; → / space also skips) -->
        <div
          v-if="skipOffered"
          class="absolute bottom-8 inset-x-0 flex justify-center gap-4 z-[55]"
        >
          <button
            type="button"
            @click="skipPoint"
            class="px-6 py-3 rounded-xl bg-slate-700/90 hover:bg-slate-600 text-white font-semibold shadow-lg touch-manipulation"
          >
            {{ $t('calibration.skipPoint') }} →
          </button>
          <button
            type="button"
            @click="resetCalibration"
            class="px-6 py-3 rounded-xl bg-slate-800/90 hover:bg-slate-700 text-slate-300 font-medium shadow-lg touch-manipulation"
          >
            {{ $t('calibration.stop') }}
          </button>
        </div>
      </template>

      <!-- Saving -->
      <div
        v-if="saving"
        class="fixed inset-0 z-[60] flex items-center justify-center bg-slate-900"
      >
        <div class="animate-spin rounded-full h-12 w-12 border-b-2 border-white"></div>
      </div>

      <!-- Review after a calibration or a test -->
      <div
        v-if="review"
        class="fixed inset-0 z-[60] bg-gray-950/92 pointer-events-none"
      >
        <!-- Gaze samples, spread circles, error lines, targets -->
        <svg class="absolute inset-0 w-full h-full pointer-events-none z-[15]">
          <template v-for="(p, idx) in review.points" :key="`l-${idx}`">
            <line
              v-if="review.mode === 'test' && p.center"
              :x1="p.center.x"
              :y1="p.center.y"
              :x2="p.targetX"
              :y2="p.targetY"
              stroke="#f87171"
              stroke-width="2"
              stroke-dasharray="6 4"
            />
          </template>
        </svg>
        <div class="absolute inset-0 pointer-events-none">
          <template v-for="(p, idx) in review.points" :key="idx">
            <div
              v-for="(s, si) in p.samples"
              :key="`s-${idx}-${si}`"
              class="absolute w-2 h-2 rounded-full bg-cyan-400/85 -translate-x-1/2 -translate-y-1/2 z-[10]"
              :style="{ left: `${s.x}px`, top: `${s.y}px` }"
            />
            <!-- Circle: center = geometric median gaze, diameter = 2 × median distance (stability) -->
            <div
              v-if="p.center"
              class="absolute rounded-full border-2 border-amber-400/95 bg-amber-400/[0.12] -translate-x-1/2 -translate-y-1/2 z-[20] box-border"
              :style="{
                left: `${p.center.x}px`,
                top: `${p.center.y}px`,
                width: `${Math.max(p.spread ?? 0, MIN_REVIEW_CIRCLE_PX)}px`,
                height: `${Math.max(p.spread ?? 0, MIN_REVIEW_CIRCLE_PX)}px`,
              }"
            />
            <!-- Target: crosshair (grey when skipped) -->
            <div
              class="absolute z-[30] -translate-x-1/2 -translate-y-1/2 w-0 h-0"
              :style="{ left: `${p.targetX}px`, top: `${p.targetY}px` }"
            >
              <div
                :class="['absolute left-1/2 top-1/2 h-9 w-px -translate-x-1/2 -translate-y-1/2 rounded-full shadow-[0_0_3px_rgba(0,0,0,0.9)]', p.skipped ? 'bg-gray-500' : 'bg-white']"
              />
              <div
                :class="['absolute left-1/2 top-1/2 w-9 h-px -translate-x-1/2 -translate-y-1/2 rounded-full shadow-[0_0_3px_rgba(0,0,0,0.9)]', p.skipped ? 'bg-gray-500' : 'bg-white']"
              />
              <div class="absolute left-3 top-3 whitespace-nowrap text-[11px] font-mono text-gray-300">
                <template v-if="p.skipped">{{ $t('calibration.skipped') }}</template>
                <template v-else>
                  <span v-if="review.mode === 'test' && p.errorPx != null" class="text-red-300">Δ {{ Math.round(p.errorPx) }} px · </span>
                  {{ formatDuration(p.timeToFixationMs) }}
                </template>
              </div>
            </div>
          </template>
        </div>

        <!-- Panel -->
        <div class="pointer-events-auto absolute top-4 left-1/2 -translate-x-1/2 w-[min(46rem,calc(100%-2rem))] z-[70] rounded-2xl bg-gray-900/90 border border-gray-700 shadow-2xl px-5 py-4 text-center">
          <div class="flex items-center justify-between gap-3">
            <p class="text-white text-lg font-semibold">
              {{ review.mode === 'test' ? $t('calibration.testReviewTitle') : $t('calibration.reviewTitle') }}
            </p>
            <button
              type="button"
              @click="reviewPanelExpanded = !reviewPanelExpanded"
              class="text-xs text-gray-400 hover:text-white underline"
            >
              {{ reviewPanelExpanded ? $t('calibration.hideDetails') : $t('calibration.showDetails') }}
            </button>
          </div>

          <template v-if="reviewPanelExpanded">
            <div v-if="review.metrics" class="mt-3 grid grid-cols-2 sm:grid-cols-4 gap-2 text-left">
              <div v-if="review.mode === 'test'" class="rounded-lg bg-gray-800 px-3 py-2">
                <div class="text-[11px] uppercase tracking-wide text-gray-400">{{ $t('calibration.metrics.accuracy') }}</div>
                <div class="text-white font-semibold">{{ formatDistance(review.metrics.accuracy_median_px, review.metrics.accuracy_median_pct) }}</div>
              </div>
              <div v-else class="rounded-lg bg-gray-800 px-3 py-2">
                <div class="text-[11px] uppercase tracking-wide text-gray-400">{{ $t('calibration.metrics.fitResidual') }}</div>
                <div class="text-white font-semibold">{{ formatDistance(review.metrics.fit_residual_median_px, review.metrics.fit_residual_median_pct) }}</div>
              </div>
              <div class="rounded-lg bg-gray-800 px-3 py-2">
                <div class="text-[11px] uppercase tracking-wide text-gray-400">{{ $t('calibration.metrics.stability') }}</div>
                <div class="text-white font-semibold">{{ formatDistance(review.metrics.stability_median_px, review.metrics.stability_median_pct) }}</div>
              </div>
              <div class="rounded-lg bg-gray-800 px-3 py-2">
                <div class="text-[11px] uppercase tracking-wide text-gray-400">{{ $t('calibration.metrics.timeToFixation') }}</div>
                <div class="text-white font-semibold">
                  {{ formatDuration(review.metrics.time_to_fixation_median_ms) }}
                  <span v-if="review.metrics.time_to_fixation_trend_ms != null" class="text-xs font-normal text-gray-400">
                    ({{ formatTrend(review.metrics.time_to_fixation_trend_ms) }})
                  </span>
                </div>
              </div>
              <div class="rounded-lg bg-gray-800 px-3 py-2">
                <div class="text-[11px] uppercase tracking-wide text-gray-400">{{ $t('calibration.metrics.points') }}</div>
                <div class="text-white font-semibold">{{ review.metrics.points_completed }} / {{ review.metrics.points_total }}</div>
              </div>
            </div>
            <p class="text-gray-400 text-xs mt-3">
              {{ review.mode === 'test' ? $t('calibration.testReviewHint') : $t('calibration.reviewHint') }}
            </p>
          </template>

          <div class="mt-4 flex flex-wrap justify-center gap-3">
            <button
              v-if="review.calibrationId"
              type="button"
              @click="startTestFromReview"
              class="px-6 py-3 rounded-xl bg-primary-600 hover:bg-primary-700 text-white font-semibold shadow-lg touch-manipulation"
            >
              {{ review.mode === 'test' ? $t('calibration.testAgain') : $t('calibration.testThisCalibration') }}
            </button>
            <button
              type="button"
              @click="dismissReview"
              class="px-6 py-3 rounded-xl bg-gray-700 hover:bg-gray-600 text-white font-semibold shadow-lg touch-manipulation"
            >
              {{ $t('calibration.reviewDone') }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onBeforeUnmount, inject, type Ref } from 'vue';
import { useEyeTracking } from '../composables/useEyeTracking';
import { usersAPI, calibrationAPI, configAPI } from '../services/api';
import { safeExitFullscreen } from '../utils/fullscreen';
import { applyAffineTransformation } from '../utils/calibration';
import { useI18n } from 'vue-i18n';
import CalibrationTarget from '../components/CalibrationTarget.vue';
import {
  DEFAULT_CALIBRATION_SETTINGS,
  normalizeCalibrationSettings,
  type CalibrationPhase,
  type CalibrationSettings,
} from '../utils/calibrationSettings';
import { formatDate, formatDistance, formatDuration, formatTrend } from '../utils/calibrationFormat';
import { playRewardSound, unlockCalibrationAudio } from '../utils/calibrationSound';
import type { CalibrationMetrics, CalibrationSummary, UserRead } from '../types/api';
import type { CalibrationCoefficients, GazePoint } from '../types/tracking';

const { t, locale } = useI18n();

// Get calibration state from App.vue to hide sidebar
const isCalibratingApp = inject<Ref<boolean>>('isCalibrating', ref(false));

type RunMode = 'calibration' | 'test';

interface TargetPosition {
  x: number
  y: number
  label: string
}

interface GazeSample {
  x: number
  y: number
  screenX?: number
  screenY?: number
  timestamp: number
}

/** One target of a run (calibration or test), as sent to the backend */
interface PointRecord {
  position: TargetPosition
  targetX: number
  targetY: number
  samples: GazeSample[]
  skipped: boolean
  time_to_fixation_ms: number | null
  time_to_complete_ms: number | null
  attempts: number
}

/** A tracker message received during the acquisition window */
interface WindowSample extends GazeSample {
  /** Gaze used for detection: raw (calibration) or corrected with the tested calibration (test) */
  gx: number
  gy: number
  valid: boolean
  inZone: boolean
}

interface ReviewPoint {
  targetX: number
  targetY: number
  skipped: boolean
  samples: GazePoint[]
  center: GazePoint | null
  spread: number | null
  errorPx: number | null
  timeToFixationMs: number | null
}

interface ReviewState {
  mode: RunMode
  calibrationId: number | null
  metrics: CalibrationMetrics | null
  points: ReviewPoint[]
}

/** Gaze may leave the zone (noise, blink) this long before the fixation is considered lost */
const FIXATION_LOSS_GRACE_MS = 250;
/** Minimum points needed to compute the affine transformation (backend requirement) */
const MIN_POINTS_FOR_CALIBRATION = 3;
const MIN_REVIEW_CIRCLE_PX = 14;

// Eye tracking - raw gaze during calibration and test (the test applies the tested calibration itself)
const {
  isConnected,
  connectionStatus,
  gazePoint,
  trackingData,
  fps,
  skipCalibration,
  isFullscreen: trackingIsFullscreen,
} = useEyeTracking({ skipCalibration: true, initialIsFullscreen: true });

// Settings
const settings = ref<CalibrationSettings>({ ...DEFAULT_CALIBRATION_SETTINGS });
const screenHeight = ref(window.innerHeight);

/** Settings converted from % of screen height to pixels */
const pixelSizes = computed(() => {
  const h = screenHeight.value / 100;
  const s = settings.value;
  const fixation = s.target_fixation_diameter_pct * h;
  return {
    animated: s.target_animated_diameter_pct * h,
    fixation,
    detectionRadius: s.detection_radius_pct * h,
    dispersionTolerance: s.dispersion_tolerance_pct * h,
    ringDiameter: Math.max(fixation * 2, fixation + 24),
    rewardDiameter: s.target_animated_diameter_pct * h,
  };
});

// Run state
const isRunning = ref(false);
const runMode = ref<RunMode>('calibration');
const runPositions = ref<TargetPosition[]>([]);
const currentPosition = ref<number | null>(null);
const runRecords = ref<PointRecord[]>([]);
const selectedUser = ref<UserRead | null>(null);
const activeCalibration = ref<CalibrationSummary | null>(null);
/** Calibration used to correct gaze during a test */
const testCalibration = ref<{ id: number; coefficients: CalibrationCoefficients | null } | null>(null);
const statusMessage = ref<string | null>(null);
const saving = ref(false);
const review = ref<ReviewState | null>(null);
const reviewPanelExpanded = ref(true);

const canStart = computed(() => isConnected.value && !!selectedUser.value);
const completedCount = computed(() => runRecords.value.filter((r) => !r.skipped).length);

// Target display state (updated by the animation loop)
const phase = ref<CalibrationPhase>('attract');
const targetPos = ref<GazePoint>({ x: 0, y: 0 });
const targetDiameter = ref(0);
const flowerOpacity = ref(1);
const donutProgress = ref(0);
const attractVariant = ref(0);
const skipOffered = ref(false);
const debugGaze = ref<GazePoint | null>(null);

// State machine internals (non-reactive, updated at tracker rate)
let rafId: number | null = null;
let phaseStartedAt = 0;
let pointStartedAt = 0;
let firstFixationAt: number | null = null;
let acquisitionAttempts = 0;
let attractStartedAt = 0;
let attractVariantBase = 0;
let fixationStartedAt: number | null = null;
let lastInZoneAt = -Infinity;
let travelFrom: GazePoint = { x: 0, y: 0 };
let windowSamples: WindowSample[] = [];

// ---------------------------------------------------------------------------
// Positions
// ---------------------------------------------------------------------------

/** 5 points: center and corners (10 % margin) */
const calibrationPositions = (width: number, height: number): TargetPosition[] => {
  const marginX = width * 0.1;
  const marginY = height * 0.1;
  return [
    { x: width / 2, y: height / 2, label: 'center' },
    { x: marginX, y: marginY, label: 'top-left' },
    { x: width - marginX, y: marginY, label: 'top-right' },
    { x: width - marginX, y: height - marginY, label: 'bottom-right' },
    { x: marginX, y: height - marginY, label: 'bottom-left' },
  ];
};

/** Random targets inside the same area, spread apart from each other */
const randomTestPositions = (count: number, width: number, height: number): TargetPosition[] => {
  const marginX = width * 0.1;
  const marginY = height * 0.1;
  const minDistance = height * 0.25;
  const points: TargetPosition[] = [];
  for (let i = 0; i < count; i++) {
    let candidate: TargetPosition | null = null;
    for (let attempt = 0; attempt < 200; attempt++) {
      const c = {
        x: marginX + Math.random() * (width - 2 * marginX),
        y: marginY + Math.random() * (height - 2 * marginY),
        label: `test-${i + 1}`,
      };
      // Relax the constraint if the screen is crowded
      const required = attempt < 150 ? minDistance : minDistance / 2;
      if (points.every((p) => Math.hypot(p.x - c.x, p.y - c.y) >= required)) {
        candidate = c;
        break;
      }
      candidate = c;
    }
    points.push(candidate!);
  }
  return points;
};

const loadSettings = async () => {
  try {
    const data = (await configAPI.get()) as { calibration?: unknown };
    settings.value = normalizeCalibrationSettings(data.calibration);
  } catch (error) {
    console.warn('Could not load calibration settings, using defaults:', error);
  }
};

const loadActiveCalibration = async () => {
  if (!selectedUser.value) return;
  try {
    const list = await calibrationAPI.listForUser(selectedUser.value.id);
    activeCalibration.value = list.find((c) => c.is_active) ?? null;
  } catch (error) {
    console.error('Error loading calibration history:', error);
  }
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
const easeInOutCubic = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

const median = (values: number[]) => {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
};

const currentTarget = (): TargetPosition | null =>
  currentPosition.value !== null ? runPositions.value[currentPosition.value] ?? null : null;

/** Gaze used for detection: raw during calibration, corrected by the tested calibration during a test */
const detectionGaze = (raw: GazePoint): GazePoint =>
  runMode.value === 'test' && testCalibration.value?.coefficients
    ? applyAffineTransformation(raw, testCalibration.value.coefficients)
    : raw;

// ---------------------------------------------------------------------------
// State machine
// ---------------------------------------------------------------------------

const enterPhase = (next: CalibrationPhase, now: number) => {
  phase.value = next;
  phaseStartedAt = now;
};

const enterAttract = (now: number, newPoint: boolean) => {
  enterPhase('attract', now);
  if (newPoint) {
    pointStartedAt = now;
    firstFixationAt = null;
    acquisitionAttempts = 0;
    attractVariantBase = 0;
  } else {
    // Fixation lost: keep the current look, restart the inattention timer
    attractVariantBase = attractVariant.value;
  }
  attractVariant.value = attractVariantBase;
  attractStartedAt = now;
  fixationStartedAt = null;
  windowSamples = [];
  targetDiameter.value = pixelSizes.value.animated;
  flowerOpacity.value = 1;
  donutProgress.value = 0;
};

const enterAcquire = (now: number) => {
  enterPhase('acquire', now);
  acquisitionAttempts++;
  windowSamples = [];
  targetDiameter.value = pixelSizes.value.fixation;
  flowerOpacity.value = 0;
};

const pushRecord = (target: TargetPosition, now: number, samples: GazeSample[] | null) => {
  runRecords.value.push({
    position: target,
    targetX: target.x,
    targetY: target.y,
    samples: samples ?? [],
    skipped: samples === null,
    time_to_fixation_ms: firstFixationAt !== null ? Math.round(firstFixationAt - pointStartedAt) : null,
    time_to_complete_ms: samples !== null ? Math.round(now - pointStartedAt) : null,
    attempts: acquisitionAttempts,
  });
};

const startPoint = (index: number, now: number) => {
  if (index >= runPositions.value.length) {
    void finishRun();
    return;
  }
  const isFirst = currentPosition.value === null;
  currentPosition.value = index;
  skipOffered.value = false;

  if (!isFirst && settings.value.travel_duration_ms > 0) {
    travelFrom = { ...targetPos.value };
    targetDiameter.value = pixelSizes.value.animated;
    flowerOpacity.value = 1;
    donutProgress.value = 0;
    attractVariant.value = 0;
    enterPhase('travel', now);
  } else {
    const target = runPositions.value[index];
    targetPos.value = { x: target.x, y: target.y };
    enterAttract(now, true);
  }
};

/** Evaluate the acquisition window: dispersion around the median + proportion of valid samples */
const evaluateWindow = (now: number) => {
  const target = currentTarget();
  if (!target) return;
  const s = settings.value;

  const inZone = windowSamples.filter((w) => w.valid && w.inZone);
  // If the tracker stops sending while the eyes are lost, count the missing messages as invalid
  const expected = fps.value > 0 ? (s.acquisition_window_ms / 1000) * fps.value : 0;
  const total = Math.max(windowSamples.length, Math.round(expected));

  let inliers: WindowSample[] = [];
  let ratio = 0;
  if (inZone.length >= 3 && total > 0) {
    const mx = median(inZone.map((w) => w.gx));
    const my = median(inZone.map((w) => w.gy));
    const tol = pixelSizes.value.dispersionTolerance;
    inliers = inZone.filter((w) => Math.hypot(w.gx - mx, w.gy - my) <= tol);
    ratio = inliers.length / total;
  }

  console.log(
    `${runMode.value} point ${target.label}: window ${windowSamples.length} msgs (expected ~${Math.round(expected)}), ` +
      `${inZone.length} in zone, ${inliers.length} within dispersion -> ${(ratio * 100).toFixed(0)}%`,
  );

  if (ratio >= s.min_valid_ratio_pct / 100) {
    // Raw samples are stored: the backend applies the calibration itself for tests
    pushRecord(
      target,
      now,
      inliers.map(({ x, y, screenX, screenY, timestamp }) => ({ x, y, screenX, screenY, timestamp })),
    );
    enterPhase('reward', now);
    flowerOpacity.value = 0;
    donutProgress.value = 1;
    if (s.reward_sound) playRewardSound();
  } else {
    // Quality not reached: gaze is still on the target, record a new window
    enterAcquire(now);
  }
};

/** Called for every tracker message */
const onTrackerMessage = () => {
  if (!isRunning.value || currentPosition.value === null) return;
  const target = currentTarget();
  if (!target) return;

  const now = performance.now();
  const data = trackingData.value;
  const raw = gazePoint.value;
  const valid = !!(data?.valid && raw);
  const g = valid && raw ? detectionGaze(raw) : null;
  const inZone = !!g && Math.hypot(g.x - target.x, g.y - target.y) <= pixelSizes.value.detectionRadius;

  if (settings.value.show_debug_overlay) {
    debugGaze.value = g ? { x: g.x, y: g.y } : null;
  }

  if (inZone) {
    lastInZoneAt = now;
    if (phase.value === 'attract' && fixationStartedAt === null) {
      fixationStartedAt = now;
    }
  }

  if (phase.value === 'acquire') {
    windowSamples.push({
      x: raw?.x ?? NaN,
      y: raw?.y ?? NaN,
      gx: g?.x ?? NaN,
      gy: g?.y ?? NaN,
      screenX: data?.pixelX,
      screenY: data?.pixelY,
      timestamp: Date.now(),
      valid,
      inZone,
    });
  }
};

/** Animation loop: time-based transitions and visuals */
const tick = () => {
  if (!isRunning.value) {
    rafId = null;
    return;
  }
  const now = performance.now();
  const s = settings.value;
  const target = currentTarget();
  const fixationHeld = now - lastInZoneAt <= FIXATION_LOSS_GRACE_MS;

  if (target) {
    switch (phase.value) {
      case 'travel': {
        const t = s.travel_duration_ms > 0 ? clamp01((now - phaseStartedAt) / s.travel_duration_ms) : 1;
        const e = easeInOutCubic(t);
        targetPos.value = { x: lerp(travelFrom.x, target.x, e), y: lerp(travelFrom.y, target.y, e) };
        if (t >= 1) {
          targetPos.value = { x: target.x, y: target.y };
          enterAttract(now, true);
        }
        break;
      }
      case 'attract': {
        const elapsed = now - attractStartedAt;
        attractVariant.value = attractVariantBase + Math.floor(elapsed / (s.inattention_change_s * 1000));
        if (fixationStartedAt !== null && !fixationHeld) {
          fixationStartedAt = null;
        }
        if (fixationStartedAt !== null && now - fixationStartedAt >= s.min_fixation_ms) {
          // Time to fixation = target arrival → first fixation detected (start of that fixation)
          if (firstFixationAt === null) firstFixationAt = fixationStartedAt;
          enterPhase('stabilize', now);
        }
        break;
      }
      case 'stabilize': {
        if (!fixationHeld) {
          enterAttract(now, false);
          break;
        }
        const t = s.stabilization_ms > 0 ? clamp01((now - phaseStartedAt) / s.stabilization_ms) : 1;
        targetDiameter.value = lerp(pixelSizes.value.animated, pixelSizes.value.fixation, easeInOutCubic(t));
        flowerOpacity.value = 1 - t;
        donutProgress.value = (now - phaseStartedAt) / (s.stabilization_ms + s.acquisition_window_ms);
        if (t >= 1) enterAcquire(now);
        break;
      }
      case 'acquire': {
        if (!fixationHeld) {
          enterAttract(now, false);
          break;
        }
        const elapsed = now - phaseStartedAt;
        donutProgress.value = (s.stabilization_ms + elapsed) / (s.stabilization_ms + s.acquisition_window_ms);
        if (elapsed >= s.acquisition_window_ms) evaluateWindow(now);
        break;
      }
      case 'reward': {
        if (now - phaseStartedAt >= s.reward_duration_ms) {
          startPoint((currentPosition.value ?? 0) + 1, now);
        }
        break;
      }
    }

    if (
      !skipOffered.value &&
      (phase.value === 'attract' || phase.value === 'stabilize' || phase.value === 'acquire') &&
      now - pointStartedAt >= s.skip_offer_delay_s * 1000
    ) {
      skipOffered.value = true;
    }
  }

  rafId = isRunning.value ? requestAnimationFrame(tick) : null;
};

const stopLoop = () => {
  if (rafId !== null) {
    cancelAnimationFrame(rafId);
    rafId = null;
  }
};

const skipPoint = () => {
  if (!isRunning.value || currentPosition.value === null) return;
  if (phase.value === 'reward' || phase.value === 'travel') return;
  const target = currentTarget();
  if (!target) return;
  const now = performance.now();
  console.log(`${runMode.value} point ${target.label} skipped`);
  pushRecord(target, now, null);
  startPoint(currentPosition.value + 1, now);
};

const handleKeydown = (e: KeyboardEvent) => {
  if (!isRunning.value) return;
  if (e.key === 'ArrowRight' || e.key === ' ') {
    e.preventDefault();
    skipPoint();
  }
};

watch(trackingData, onTrackerMessage, { flush: 'sync' });

// ---------------------------------------------------------------------------
// Start / finish
// ---------------------------------------------------------------------------

const isDocumentFullscreen = () => {
  const doc = document as Document & {
    webkitFullscreenElement?: Element | null
    msFullscreenElement?: Element | null
  };
  return !!(doc.fullscreenElement || doc.webkitFullscreenElement || doc.msFullscreenElement);
};

const enterFullscreen = async () => {
  if (isDocumentFullscreen()) return;
  try {
    const element = document.documentElement as HTMLElement & {
      webkitRequestFullscreen?: () => Promise<void>
      msRequestFullscreen?: () => Promise<void>
    };
    let fullscreenPromise: Promise<void> | undefined;
    if (element.requestFullscreen) {
      fullscreenPromise = element.requestFullscreen();
    } else if (element.webkitRequestFullscreen) {
      fullscreenPromise = element.webkitRequestFullscreen();
    } else if (element.msRequestFullscreen) {
      fullscreenPromise = element.msRequestFullscreen();
    }
    if (fullscreenPromise) {
      await fullscreenPromise;
      // Wait for fullscreen to be effective, then for dimensions to update
      await new Promise<void>((resolve) => {
        const check = () => {
          if (isDocumentFullscreen()) {
            requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
          } else {
            setTimeout(check, 50);
          }
        };
        check();
      });
    }
  } catch (error) {
    console.warn('Could not enter fullscreen mode:', error);
  }
};

const startRun = async (mode: RunMode) => {
  if (!canStart.value) return;
  // Must run inside the click gesture so the reward sound is allowed to play
  unlockCalibrationAudio();
  statusMessage.value = null;

  if (mode === 'test') {
    const target = review.value?.calibrationId
      ? { id: review.value.calibrationId }
      : activeCalibration.value
        ? { id: activeCalibration.value.id }
        : null;
    if (!target) return;
    try {
      // Coefficients of the exact calibration under test (not whatever is loaded elsewhere)
      const detail = await calibrationAPI.get(target.id);
      testCalibration.value = { id: detail.id, coefficients: detail.affine_coefficients ?? null };
    } catch (error) {
      console.error('Could not load calibration to test:', error);
      statusMessage.value = t('calibration.loadCalibrationError');
      return;
    }
  }

  review.value = null;
  isCalibratingApp.value = true; // hide sidebar
  if (trackingIsFullscreen) trackingIsFullscreen.value = true;
  // Raw gaze: the detection zone absorbs the offset (calibration) / the test applies its calibration
  if (skipCalibration) skipCalibration.value = true;

  await enterFullscreen();
  // Refresh settings (they may have been changed in Setup since the page was opened)
  await loadSettings();
  await new Promise<void>((resolve) => setTimeout(resolve, 100));

  const width = window.innerWidth;
  const height = window.innerHeight;
  screenHeight.value = height;
  runMode.value = mode;
  runPositions.value =
    mode === 'test'
      ? randomTestPositions(settings.value.test_point_count, width, height)
      : calibrationPositions(width, height);
  console.log(`Starting ${mode}:`, runPositions.value, 'settings:', settings.value);

  runRecords.value = [];
  currentPosition.value = null;
  lastInZoneAt = -Infinity;
  debugGaze.value = null;
  isRunning.value = true;

  startPoint(0, performance.now());
  stopLoop();
  rafId = requestAnimationFrame(tick);
};

const runPayload = () => ({
  points: runRecords.value,
  screen_width: window.innerWidth,
  screen_height: screenHeight.value,
  settings: settings.value,
});

const finishRun = async () => {
  isRunning.value = false;
  currentPosition.value = null;
  skipOffered.value = false;
  stopLoop();

  const records = runRecords.value;
  const completed = records.filter((r) => !r.skipped).length;

  if (runMode.value === 'calibration' && completed < MIN_POINTS_FOR_CALIBRATION) {
    // Not enough points for an affine transformation: keep the previous calibration
    statusMessage.value = t('calibration.notEnoughPoints', { count: completed, min: MIN_POINTS_FOR_CALIBRATION });
    closeRun();
    return;
  }
  if (runMode.value === 'test' && completed === 0) {
    statusMessage.value = t('calibration.testNoPoint');
    closeRun();
    return;
  }
  if (!selectedUser.value) {
    closeRun();
    return;
  }

  saving.value = true;
  try {
    if (runMode.value === 'calibration') {
      const response = (await calibrationAPI.process({
        user_id: selectedUser.value.id,
        timestamp: Date.now(),
        ...runPayload(),
      })) as {
        calibration_id?: number
        metrics?: CalibrationMetrics
        points?: Array<{ targetX: number; targetY: number; averageGazeX: number; averageGazeY: number; gaze_spread_diameter: number; position?: { label?: string } }>
      };
      if (!saving.value) return; // run aborted (Esc) while saving
      const processed = response.points ?? [];
      review.value = {
        mode: 'calibration',
        calibrationId: response.calibration_id ?? null,
        metrics: response.metrics ?? null,
        points: records.map((r) => {
          const p = processed.find((q) => q.targetX === r.targetX && q.targetY === r.targetY);
          return {
            targetX: r.targetX,
            targetY: r.targetY,
            skipped: r.skipped,
            samples: r.samples.map(({ x, y }) => ({ x, y })),
            center: p ? { x: p.averageGazeX, y: p.averageGazeY } : null,
            spread: p?.gaze_spread_diameter ?? null,
            errorPx: null,
            timeToFixationMs: r.time_to_fixation_ms,
          };
        }),
      };
    } else if (testCalibration.value) {
      const coefficients = testCalibration.value.coefficients;
      const response = await calibrationAPI.createTest(testCalibration.value.id, runPayload());
      if (!saving.value) return; // run aborted (Esc) while saving
      review.value = {
        mode: 'test',
        calibrationId: testCalibration.value.id,
        metrics: response.metrics ?? null,
        points: (response.points ?? []).map((p) => {
          const res = p.result as { gazeX: number; gazeY: number; gaze_spread_diameter: number; error_px: number } | null | undefined;
          return {
            targetX: p.targetX,
            targetY: p.targetY,
            skipped: p.skipped,
            samples: p.samples.map((s) => applyAffineTransformation({ x: s.x, y: s.y }, coefficients)),
            center: res ? { x: res.gazeX, y: res.gazeY } : null,
            spread: res?.gaze_spread_diameter ?? null,
            errorPx: res?.error_px ?? null,
            timeToFixationMs: p.time_to_fixation_ms ?? null,
          };
        }),
      };
    }
    reviewPanelExpanded.value = true;
    void loadActiveCalibration();
  } catch (error) {
    console.error(`Error saving ${runMode.value}:`, error);
    statusMessage.value = t('calibration.saveError');
    closeRun();
  } finally {
    saving.value = false;
  }
};

const startTestFromReview = () => {
  void startRun('test');
};

const dismissReview = () => {
  review.value = null;
  closeRun();
};

/** Leave calibration mode: restore corrected gaze, sidebar and window */
const closeRun = () => {
  stopLoop();
  isRunning.value = false;
  currentPosition.value = null;
  runRecords.value = [];
  skipOffered.value = false;
  testCalibration.value = null;
  if (skipCalibration) skipCalibration.value = false;
  isCalibratingApp.value = false;
  void safeExitFullscreen();
};

const resetCalibration = () => {
  review.value = null;
  saving.value = false;
  closeRun();
};

const loadSelectedUser = async () => {
  const savedUserId = localStorage.getItem('selectedUserId');
  if (savedUserId) {
    try {
      const userId = parseInt(savedUserId);
      selectedUser.value = await usersAPI.get(userId);
      await loadActiveCalibration();
    } catch (error) {
      console.error('Error loading selected user:', error);
    }
  }
};

// Fullscreen change handlers
let fullscreenChangeHandlers: Array<{ event: string; handler: () => void }> = [];

onMounted(() => {
  void loadSelectedUser();
  void loadSettings();
  window.addEventListener('keydown', handleKeydown);

  const handleFullscreenChange = () => {
    // If user exits fullscreen manually (ESC key), abort the run / close the review
    if (!isDocumentFullscreen() && (isRunning.value || review.value)) {
      resetCalibration();
    }
  };

  for (const event of ['fullscreenchange', 'webkitfullscreenchange', 'msfullscreenchange']) {
    document.addEventListener(event, handleFullscreenChange);
    fullscreenChangeHandlers.push({ event, handler: handleFullscreenChange });
  }
});

onBeforeUnmount(() => {
  fullscreenChangeHandlers.forEach(({ event, handler }) => {
    document.removeEventListener(event, handler);
  });
  fullscreenChangeHandlers = [];
  window.removeEventListener('keydown', handleKeydown);
  resetCalibration();
});
</script>
