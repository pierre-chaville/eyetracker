<template>
  <div
    :class="[
      'min-h-screen relative overflow-hidden',
      isCalibrating ? 'bg-slate-900' : 'bg-gray-50 dark:bg-gray-900',
    ]"
  >
    <!-- Header (hidden during calibration) -->
    <header 
      v-if="!isCalibrating"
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
    <div :class="['relative w-full', isCalibrating ? 'h-screen' : 'h-[calc(100vh-80px)]']">
      <!-- Start Button (Initial State) -->
      <div
        v-if="!isCalibrating"
        class="absolute inset-0 flex items-center justify-center"
      >
        <button
          @click="startCalibration"
          :disabled="!isConnected || !selectedUser"
          :class="[
            'px-12 py-6 rounded-xl font-semibold text-xl transition-all duration-200',
            !isConnected || !selectedUser
              ? 'bg-gray-400 dark:bg-gray-600 text-gray-200 cursor-not-allowed'
              : 'bg-primary-600 hover:bg-primary-700 text-white shadow-lg hover:shadow-xl'
          ]"
        >
          {{ $t('calibration.start') }}
        </button>
        <div v-if="!isConnected" class="absolute top-1/2 left-1/2 -translate-x-1/2 translate-y-20 text-red-600 dark:text-red-400 text-sm">
          {{ $t('calibration.notConnected') }}
        </div>
        <div v-if="!selectedUser" class="absolute top-1/2 left-1/2 -translate-x-1/2 translate-y-20 text-red-600 dark:text-red-400 text-sm">
          {{ $t('calibration.noUserSelected') }}
        </div>
        <div
          v-if="statusMessage"
          class="absolute top-1/2 left-1/2 -translate-x-1/2 translate-y-28 max-w-lg text-center text-amber-700 dark:text-amber-300 text-sm"
        >
          {{ statusMessage }}
        </div>
      </div>

      <!-- Calibration target (flower attractor → shrinking disk + donut → reward) -->
      <template v-if="isCalibrating && currentPosition !== null">
        <!-- Caregiver/debug: detection zone around the TRUE target + raw gaze -->
        <template v-if="settings.show_debug_overlay">
          <div
            v-if="phase !== 'travel'"
            class="absolute rounded-full border-2 border-dashed border-blue-400/70 bg-blue-400/5 -translate-x-1/2 -translate-y-1/2 pointer-events-none z-40"
            :style="{
              left: `${calibrationPositions[currentPosition].x}px`,
              top: `${calibrationPositions[currentPosition].y}px`,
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
            {{ currentPosition + 1 }}/{{ calibrationPositions.length }} · {{ phase }} · {{ calibrationData.length }} ✓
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

      <!-- Post-calibration review: targets, raw gaze dots, spread circles (geometric median ± median distance) -->
      <div
        v-if="calibrationReviewVisible"
        class="fixed inset-0 z-[60] bg-gray-950/92 pointer-events-none"
      >
        <div class="pointer-events-auto absolute top-4 left-0 right-0 text-center px-4 z-[70]">
          <p class="text-white text-lg font-semibold">{{ $t('calibration.reviewTitle') }}</p>
          <p class="text-gray-300 text-sm mt-2 max-w-xl mx-auto">{{ $t('calibration.reviewHint') }}</p>
          <button
            type="button"
            @click="dismissCalibrationReview"
            class="mt-5 px-8 py-3 rounded-xl bg-primary-600 hover:bg-primary-700 text-white font-semibold shadow-lg touch-manipulation"
          >
            {{ $t('calibration.reviewDone') }}
          </button>
        </div>
        <div class="absolute inset-0 pointer-events-none">
          <template v-for="(pair, idx) in calibrationReviewPairs" :key="idx">
            <!-- Raw gaze samples -->
            <div
              v-for="(s, si) in pair.raw.samplesData"
              :key="`s-${idx}-${si}`"
              class="absolute w-2 h-2 rounded-full bg-cyan-400/85 -translate-x-1/2 -translate-y-1/2 z-[10]"
              :style="{ left: `${s.x}px`, top: `${s.y}px` }"
            />
            <!-- Circle: center = geometric median gaze, diameter = 2 × median distance (precision) -->
            <div
              class="absolute rounded-full border-2 border-amber-400/95 bg-amber-400/[0.12] -translate-x-1/2 -translate-y-1/2 z-[20] box-border"
              :style="reviewCircleStyle(pair.processed)"
            />
            <!-- Calibration target: crosshair (circle = median gaze + spread) -->
            <div
              class="absolute z-[30] -translate-x-1/2 -translate-y-1/2 w-0 h-0"
              :style="{ left: `${pair.processed.targetX}px`, top: `${pair.processed.targetY}px` }"
            >
              <div
                class="absolute left-1/2 top-1/2 h-9 w-px -translate-x-1/2 -translate-y-1/2 rounded-full bg-white shadow-[0_0_3px_rgba(0,0,0,0.9)]"
              />
              <div
                class="absolute left-1/2 top-1/2 w-9 h-px -translate-x-1/2 -translate-y-1/2 rounded-full bg-white shadow-[0_0_3px_rgba(0,0,0,0.9)]"
              />
            </div>
          </template>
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
import { useI18n } from 'vue-i18n';
import CalibrationTarget from '../components/CalibrationTarget.vue';
import {
  DEFAULT_CALIBRATION_SETTINGS,
  normalizeCalibrationSettings,
  type CalibrationPhase,
  type CalibrationSettings,
} from '../utils/calibrationSettings';
import { playRewardSound, unlockCalibrationAudio } from '../utils/calibrationSound';
import type { UserRead } from '../types/api';
import type { CalibrationCoefficients, GazePoint } from '../types/tracking';

const { t } = useI18n();

// Get calibration state from App.vue to hide sidebar
const isCalibratingApp = inject<Ref<boolean>>('isCalibrating', ref(false));

interface CalibrationPosition {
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

interface CalibrationPointData {
  position: CalibrationPosition
  targetX: number
  targetY: number
  samplesData: GazeSample[]
}

interface ProcessedCalibrationPoint {
  position: CalibrationPosition
  targetX: number
  targetY: number
  averageGazeX: number
  averageGazeY: number
  gaze_spread_diameter: number
  sampleCount?: number
}

interface ProcessedCalibrationData {
  points: ProcessedCalibrationPoint[]
  affine_coefficients?: CalibrationCoefficients
}

/** A tracker message received during the acquisition window */
interface WindowSample extends GazeSample {
  valid: boolean
  inZone: boolean
}

/** Gaze may leave the zone (noise, blink) this long before the fixation is considered lost */
const FIXATION_LOSS_GRACE_MS = 250;
/** Minimum points needed to compute the affine transformation (backend requirement) */
const MIN_POINTS_FOR_CALIBRATION = 3;

// Eye tracking - skip calibration transformation during calibration
// Also set isFullscreen to true so coordinate conversion matches fullscreen mode
const {
  isConnected,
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

// Calibration state
const isCalibrating = ref(false);
const currentPosition = ref<number | null>(null);
const calibrationData = ref<CalibrationPointData[]>([]);
const selectedUser = ref<UserRead | null>(null);
const processedCalibrationData = ref<ProcessedCalibrationData | null>(null); // Store processed calibration response
const statusMessage = ref<string | null>(null);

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
let attractStartedAt = 0;
let attractVariantBase = 0;
let fixationStartedAt: number | null = null;
let lastInZoneAt = -Infinity;
let travelFrom: GazePoint = { x: 0, y: 0 };
let windowSamples: WindowSample[] = [];

/** Fullscreen review after successful process: raw samples + API metrics */
const calibrationReviewVisible = ref(false);
const calibrationReviewRaw = ref<CalibrationPointData[]>([]);
const MIN_REVIEW_CIRCLE_PX = 14;

const calibrationReviewPairs = computed(() => {
  const raw = calibrationReviewRaw.value;
  const procList = processedCalibrationData.value?.points ?? [];
  if (!raw.length || !procList.length) return [];

  // Pair by target + position label — backend may drop points with no valid samples
  return raw
    .map((r) => {
      const processed = procList.find(
        (p) =>
          p.targetX === r.targetX &&
          p.targetY === r.targetY &&
          p.position?.label === r.position.label,
      );
      return processed ? { raw: r, processed } : null;
    })
    .filter(
      (pair): pair is { raw: CalibrationPointData; processed: ProcessedCalibrationPoint } =>
        pair !== null,
    );
});

const reviewCircleStyle = (p: ProcessedCalibrationPoint) => {
  const d = Math.max(p.gaze_spread_diameter ?? 0, MIN_REVIEW_CIRCLE_PX);
  return {
    left: `${p.averageGazeX}px`,
    top: `${p.averageGazeY}px`,
    width: `${d}px`,
    height: `${d}px`,
  };
};

// Calibration positions (5 points: center, top-left, top-right, bottom-right, bottom-left)
const calibrationPositions = ref<CalibrationPosition[]>([]);

const initializePositions = () => {
  // Use window dimensions (logical pixels) which match the coordinate system of gazePoint
  const width = window.innerWidth;
  const height = window.innerHeight;
  screenHeight.value = height;

  const marginX = width * 0.1;
  const marginY = height * 0.1;

  calibrationPositions.value = [
    { x: width / 2, y: height / 2, label: 'center' },
    { x: marginX, y: marginY, label: 'top-left' },
    { x: width - marginX, y: marginY, label: 'top-right' },
    { x: width - marginX, y: height - marginY, label: 'bottom-right' },
    { x: marginX, y: height - marginY, label: 'bottom-left' },
  ];
};

const loadSettings = async () => {
  try {
    const data = (await configAPI.get()) as { calibration?: unknown };
    settings.value = normalizeCalibrationSettings(data.calibration);
  } catch (error) {
    console.warn('Could not load calibration settings, using defaults:', error);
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

const currentTarget = (): CalibrationPosition | null =>
  currentPosition.value !== null ? calibrationPositions.value[currentPosition.value] ?? null : null;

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
  windowSamples = [];
  targetDiameter.value = pixelSizes.value.fixation;
  flowerOpacity.value = 0;
};

const startPoint = (index: number, now: number) => {
  if (index >= calibrationPositions.value.length) {
    void finishCalibration();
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
    const target = calibrationPositions.value[index];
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
    const mx = median(inZone.map((w) => w.x));
    const my = median(inZone.map((w) => w.y));
    const tol = pixelSizes.value.dispersionTolerance;
    inliers = inZone.filter((w) => Math.hypot(w.x - mx, w.y - my) <= tol);
    ratio = inliers.length / total;
  }

  console.log(
    `Calibration point ${target.label}: window ${windowSamples.length} msgs (expected ~${Math.round(expected)}), ` +
      `${inZone.length} in zone, ${inliers.length} within dispersion -> ${(ratio * 100).toFixed(0)}%`,
  );

  if (ratio >= s.min_valid_ratio_pct / 100) {
    calibrationData.value.push({
      position: target,
      targetX: target.x,
      targetY: target.y,
      samplesData: inliers.map(({ x, y, screenX, screenY, timestamp }) => ({ x, y, screenX, screenY, timestamp })),
    });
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
  if (!isCalibrating.value || currentPosition.value === null) return;
  const target = currentTarget();
  if (!target) return;

  const now = performance.now();
  const data = trackingData.value;
  const g = gazePoint.value;
  const valid = !!(data?.valid && g);
  const inZone =
    valid && !!g && Math.hypot(g.x - target.x, g.y - target.y) <= pixelSizes.value.detectionRadius;

  if (settings.value.show_debug_overlay) {
    debugGaze.value = valid && g ? { x: g.x, y: g.y } : null;
  }

  if (inZone) {
    lastInZoneAt = now;
    if (phase.value === 'attract' && fixationStartedAt === null) {
      fixationStartedAt = now;
    }
  }

  if (phase.value === 'acquire') {
    windowSamples.push({
      x: g?.x ?? NaN,
      y: g?.y ?? NaN,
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
  if (!isCalibrating.value) {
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

  rafId = isCalibrating.value ? requestAnimationFrame(tick) : null;
};

const stopLoop = () => {
  if (rafId !== null) {
    cancelAnimationFrame(rafId);
    rafId = null;
  }
};

const skipPoint = () => {
  if (!isCalibrating.value || currentPosition.value === null || phase.value === 'reward') return;
  console.log(`Calibration point ${currentTarget()?.label} skipped`);
  startPoint(currentPosition.value + 1, performance.now());
};

const handleKeydown = (e: KeyboardEvent) => {
  if (!isCalibrating.value) return;
  if (e.key === 'ArrowRight' || e.key === ' ') {
    e.preventDefault();
    skipPoint();
  }
};

watch(trackingData, onTrackerMessage, { flush: 'sync' });

// ---------------------------------------------------------------------------
// Start / finish
// ---------------------------------------------------------------------------

const startCalibration = async () => {
  if (!isConnected.value || !selectedUser.value) {
    return;
  }
  // Must run inside the click gesture so the reward sound is allowed to play
  unlockCalibrationAudio();
  statusMessage.value = null;

  // Set calibration state in App.vue to hide sidebar
  isCalibratingApp.value = true;

  // Set fullscreen state in eye tracking composable BEFORE entering fullscreen
  // This ensures coordinate conversion uses fullscreen mode
  if (trackingIsFullscreen) {
    trackingIsFullscreen.value = true;
  }
  // Raw (uncorrected) gaze is needed: the detection zone absorbs the current offset
  if (skipCalibration) {
    skipCalibration.value = true;
  }

  // Enter fullscreen mode and wait for it to complete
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

      // Wait for fullscreen change event and then wait for dimensions to update
      await new Promise<void>((resolve) => {
        const checkFullscreen = () => {
          const doc = document as Document & {
            webkitFullscreenElement?: Element | null
            msFullscreenElement?: Element | null
          };
          const isFullscreen = !!(
            doc.fullscreenElement ||
            doc.webkitFullscreenElement ||
            doc.msFullscreenElement
          );
          if (isFullscreen) {
            requestAnimationFrame(() => {
              requestAnimationFrame(() => {
                resolve();
              });
            });
          } else {
            setTimeout(checkFullscreen, 50);
          }
        };
        checkFullscreen();
      });
    }
  } catch (error) {
    console.warn('Could not enter fullscreen mode:', error);
  }

  // Refresh settings (they may have been changed in Setup since the page was opened)
  await loadSettings();

  // Wait a bit more to ensure all coordinate systems are aligned
  await new Promise<void>((resolve) => setTimeout(resolve, 100));
  initializePositions();
  console.log('Calibration positions:', calibrationPositions.value, 'settings:', settings.value);

  calibrationData.value = [];
  currentPosition.value = null;
  lastInZoneAt = -Infinity;
  debugGaze.value = null;
  isCalibrating.value = true;

  startPoint(0, performance.now());
  stopLoop();
  rafId = requestAnimationFrame(tick);
};

const finishCalibration = async () => {
  isCalibrating.value = false;
  currentPosition.value = null;
  stopLoop();

  if (calibrationData.value.length < MIN_POINTS_FOR_CALIBRATION) {
    // Not enough points for an affine transformation: keep the previous calibration
    statusMessage.value = t('calibration.notEnoughPoints', {
      count: calibrationData.value.length,
      min: MIN_POINTS_FOR_CALIBRATION,
    });
    validateCalibration();
    return;
  }

  if (selectedUser.value) {
    try {
      const calibrationRequest = {
        user_id: selectedUser.value.id,
        timestamp: Date.now(),
        points: calibrationData.value.map(point => ({
          position: point.position,
          targetX: point.targetX,
          targetY: point.targetY,
          samples: point.samplesData,
        })),
      };

      const response = await calibrationAPI.process(calibrationRequest);
      console.log('Calibration processed and saved:', response);
      const data = response as unknown as ProcessedCalibrationData;
      processedCalibrationData.value = data;

      if (data.points?.length) {
        calibrationReviewRaw.value = calibrationData.value.map(p => ({
          ...p,
          samplesData: [...p.samplesData],
        }));
        calibrationData.value = [];
        calibrationReviewVisible.value = true;
        return;
      }
    } catch (error) {
      console.error('Error processing calibration data:', error);
      alert('Error saving calibration data. Please try again.');
    }
  }

  validateCalibration();
};

const dismissCalibrationReview = () => {
  calibrationReviewVisible.value = false;
  calibrationReviewRaw.value = [];
  validateCalibration();
};

const validateCalibration = () => {
  // Calibration is already saved; re-enable calibration transformation
  if (skipCalibration) {
    skipCalibration.value = false;
  }

  // Reset calibration state in App.vue to show sidebar
  isCalibratingApp.value = false;

  exitFullscreen();
  stopLoop();

  isCalibrating.value = false;
  currentPosition.value = null;
  calibrationData.value = [];
  calibrationReviewVisible.value = false;
  calibrationReviewRaw.value = [];
  processedCalibrationData.value = null;
  skipOffered.value = false;
};

const exitFullscreen = () => {
  void safeExitFullscreen();
};

const resetCalibration = () => {
  isCalibrating.value = false;
  currentPosition.value = null;
  calibrationData.value = [];
  processedCalibrationData.value = null;
  calibrationReviewVisible.value = false;
  calibrationReviewRaw.value = [];
  skipOffered.value = false;
  stopLoop();

  // Re-enable calibration transformation after calibration
  if (skipCalibration) {
    skipCalibration.value = false;
  }

  // Reset calibration state in App.vue to show sidebar
  isCalibratingApp.value = false;

  exitFullscreen();
};

const loadSelectedUser = async () => {
  const savedUserId = localStorage.getItem('selectedUserId');
  if (savedUserId) {
    try {
      const userId = parseInt(savedUserId);
      selectedUser.value = await usersAPI.get(userId);
    } catch (error) {
      console.error('Error loading selected user:', error);
    }
  }
};

// Fullscreen change handlers
let fullscreenChangeHandlers: Array<{ event: string; handler: () => void }> = [];

onMounted(() => {
  initializePositions();
  loadSelectedUser();
  void loadSettings();
  window.addEventListener('keydown', handleKeydown);

  const handleFullscreenChange = () => {
    // If user exits fullscreen manually (ESC key), reset calibration state
    const doc = document as Document & {
      webkitFullscreenElement?: Element | null
      msFullscreenElement?: Element | null
    };
    if (!doc.fullscreenElement && !doc.webkitFullscreenElement && !doc.msFullscreenElement) {
      if (isCalibrating.value || calibrationReviewVisible.value) {
        resetCalibration();
      }
    }
  };

  document.addEventListener('fullscreenchange', handleFullscreenChange);
  document.addEventListener('webkitfullscreenchange', handleFullscreenChange);
  document.addEventListener('msfullscreenchange', handleFullscreenChange);

  fullscreenChangeHandlers = [
    { event: 'fullscreenchange', handler: handleFullscreenChange },
    { event: 'webkitfullscreenchange', handler: handleFullscreenChange },
    { event: 'msfullscreenchange', handler: handleFullscreenChange },
  ];
});

onBeforeUnmount(() => {
  fullscreenChangeHandlers.forEach(({ event, handler }) => {
    document.removeEventListener(event, handler);
  });
  window.removeEventListener('keydown', handleKeydown);

  // Exit fullscreen if still in calibration when component unmounts
  exitFullscreen();

  // Reset calibration state in App.vue
  isCalibratingApp.value = false;

  resetCalibration();
});
</script>
