<template>
  <div :class="['min-h-screen bg-gradient-to-br from-primary-50 via-white to-primary-50 dark:from-gray-900 dark:via-gray-800 dark:to-gray-900', isFullscreen ? 'p-0' : 'p-8']">
    <div :class="['mx-auto', isFullscreen ? 'w-full h-screen' : 'max-w-6xl']">
      <!-- Header (hidden in fullscreen) -->
      <h1 v-if="!isFullscreen" class="text-4xl font-bold text-gray-900 dark:text-white mb-8">{{ $t('sidebar.keyboard') }}</h1>
      
      <!-- Control Panel (hidden in fullscreen) -->
      <div v-if="!isFullscreen" class="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6 mb-6">
        <div class="flex items-center justify-between">
          <div>
            <h2 class="text-xl font-semibold text-gray-900 dark:text-white mb-1">
              {{ $t('keyboard.title') }}
            </h2>
            <p class="text-gray-600 dark:text-gray-400 text-sm">
              {{ $t('keyboard.description') }}
            </p>
            <div class="mt-4 w-full max-w-2xl">
              <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                {{ $t('keyboard.layoutLabel') }}
              </label>
              <p class="text-xs text-gray-500 dark:text-gray-400 mb-3">
                {{ $t('keyboard.layoutHint') }}
              </p>
              <div class="flex flex-col gap-3">
                <button
                  v-for="layout in sortedKeyboardLayouts"
                  :key="layout.id"
                  type="button"
                  @click="selectedLayoutId = layout.id"
                  class="w-full text-left rounded-xl border-2 px-5 py-4 transition-all min-h-[4.5rem] flex items-center gap-4 touch-manipulation active:scale-[0.99]"
                  :class="selectedLayoutId === layout.id
                    ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/25 ring-2 ring-primary-400/40'
                    : 'border-gray-200 dark:border-gray-600 bg-white dark:bg-gray-700 hover:border-primary-300 dark:hover:border-primary-600'"
                >
                  <span
                    class="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border-2 text-sm font-bold"
                    :class="selectedLayoutId === layout.id
                      ? 'border-primary-600 bg-primary-600 text-white'
                      : 'border-gray-300 dark:border-gray-500 text-gray-500 dark:text-gray-400'"
                    aria-hidden="true"
                  >
                    <svg
                      v-if="selectedLayoutId === layout.id"
                      class="h-6 w-6"
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                      stroke-width="2.5"
                    >
                      <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
                    </svg>
                  </span>
                  <div class="min-w-0 flex-1">
                    <p class="text-lg font-semibold text-gray-900 dark:text-white">{{ layout.name }}</p>
                    <p
                      v-if="layout.description"
                      class="text-sm text-gray-500 dark:text-gray-400 mt-0.5 line-clamp-2"
                    >
                      {{ layout.description }}
                    </p>
                  </div>
                </button>
                <div
                  v-if="sortedKeyboardLayouts.length === 0"
                  class="rounded-xl border-2 border-dashed border-gray-300 dark:border-gray-600 px-4 py-8 text-center text-sm text-gray-500 dark:text-gray-400"
                >
                  {{ $t('keyboard.layoutEmpty') }}
                </div>
              </div>
              <p v-if="layoutError" class="text-xs text-red-600 dark:text-red-400 mt-2">
                {{ layoutError }}
              </p>
            </div>
          </div>
          <div class="flex items-center space-x-4">
            <button
              @click="toggleCommunication"
              :disabled="isLoading"
              :class="[
                'px-6 py-3 rounded-lg font-semibold transition-all duration-200',
                isActive
                  ? 'bg-red-600 hover:bg-red-700 text-white'
                  : 'bg-primary-600 hover:bg-primary-700 text-white',
                isLoading ? 'opacity-50 cursor-not-allowed' : ''
              ]"
            >
              <span v-if="isLoading">{{ $t('keyboard.loading') }}</span>
              <span v-else-if="isActive">{{ $t('keyboard.stop') }}</span>
              <span v-else>{{ $t('keyboard.start') }}</span>
            </button>
          </div>
        </div>
        
        <!-- Status Messages -->
        <div v-if="error" class="mt-4 p-4 bg-red-100 dark:bg-red-900/30 border border-red-300 dark:border-red-700 rounded-lg">
          <p class="text-red-800 dark:text-red-200 text-sm">{{ error }}</p>
        </div>
      </div>
      
      <!-- Keyboard Grid Layout -->
      <div 
        ref="gridContainer"
        :class="['bg-white dark:bg-gray-800 relative', isFullscreen ? 'h-screen w-screen rounded-none overflow-hidden flex flex-col' : 'rounded-xl shadow-lg p-6']"
        :style="gridContainerStyle"
      >
        <!-- Top bar (fullscreen): user composition (left) | caregiver STT + mic (right).
             Fixed height: text appearing in it must not move the keys she is looking at. -->
        <div
          v-if="isFullscreen"
          class="w-full h-36 flex-shrink-0 flex border-b border-gray-300 dark:border-gray-600 bg-gray-50 dark:bg-gray-700/50 cursor-pointer"
          @click="stopCommunication()"
        >
          <div
            class="flex-1 min-w-0 px-4 py-3 border-r border-gray-300 dark:border-gray-600 flex items-center overflow-y-auto"
          >
            <p
              v-if="userKeyboardDisplay"
              class="text-base sm:text-lg font-medium text-gray-900 dark:text-white break-words"
            >
              {{ userKeyboardDisplay }}
            </p>
            <p v-else class="text-sm text-gray-400 dark:text-gray-500 italic">
              {{ $t('keyboard.noUserText') }}
            </p>
          </div>
          <!-- Microphone state and what the caregiver says: outside the selectable keys -->
          <div class="flex flex-col flex-1 min-w-0 gap-2 px-4 py-3 overflow-hidden">
            <CaptureStatusIndicator
              :status="capture.status.value"
              :paused-reason="capture.pausedReason.value"
              :level="audioLevel"
              :silence-remaining="capture.silenceRemaining.value"
            />
            <CaregiverTranscript
              v-if="caregiverTranscripts.length > 0 || partialText"
              :history="caregiverTranscripts"
              :partial="partialText"
              compact
            />
            <p v-else class="text-sm italic text-gray-400 dark:text-gray-500">
              {{ $t('keyboard.noTranscription') }}
            </p>
          </div>
        </div>

        <div
          ref="keysGrid"
          class="grid"
          :class="isFullscreen ? 'w-full p-6 flex-1 min-h-0' : 'max-w-5xl mx-auto'"
          :style="keyboardGridStyle"
        >
          <div
            v-if="predictiveCount > 0"
            class="grid"
            :style="predictiveGridStyle"
          >
            <button
              v-for="colIndex in predictiveIndices"
              :key="`predictive-${colIndex}`"
              type="button"
              :data-cell="getPredictiveCellIndex(colIndex)"
              :disabled="gridLocked || !cellHasValue(getPredictiveCellIndex(colIndex))"
              :title="gridLocked ? $t('communicate.capture.gridLocked') : undefined"
              :class="[
                'rounded-lg flex items-center justify-center transition-[color,background-color,border-color,opacity,filter] duration-200 font-semibold relative overflow-hidden text-2xl text-gray-900 dark:text-white',
                getCellClasses(getPredictiveCellIndex(colIndex)),
              ]"
              :style="cellStyle"
              @click="selectCellByClick(getPredictiveCellIndex(colIndex))"
            >
              <DwellCellFill :feedback="dwellFeedback" :progress="getCellProgress(getPredictiveCellIndex(colIndex))" />
              <span class="relative z-10">{{ formatKeyDisplay(predictiveWords[colIndex] || '') }}</span>
            </button>
          </div>
          <div
            class="grid"
            :style="layoutGridStyle"
          >
            <template v-for="rowIndex in rowIndices" :key="`row-${rowIndex}`">
              <button
                v-for="colIndex in colIndices"
                :key="`cell-${rowIndex}-${colIndex}`"
                type="button"
                :data-cell="getLayoutCellIndex(rowIndex, colIndex)"
                :disabled="gridLocked || !cellHasValue(getLayoutCellIndex(rowIndex, colIndex))"
                :title="gridLocked ? $t('communicate.capture.gridLocked') : undefined"
                :class="[
                  'rounded-lg flex items-center justify-center transition-[color,background-color,border-color,opacity,filter] duration-200 font-semibold relative overflow-hidden text-3xl text-gray-900 dark:text-white',
                  getCellClasses(getLayoutCellIndex(rowIndex, colIndex)),
                ]"
                :style="cellStyle"
                @click="selectCellByClick(getLayoutCellIndex(rowIndex, colIndex))"
              >
                <DwellCellFill :feedback="dwellFeedback" :progress="getCellProgress(getLayoutCellIndex(rowIndex, colIndex))" />
                <span class="relative z-10">{{ getLayoutCellDisplay(rowIndex, colIndex) }}</span>
              </button>
            </template>
          </div>
        </div>

        <DwellRing v-if="dwellFeedback === 'ring'" :point="gazePoint" :progress="ringProgress" />

        <GazeConnectionAlert :status="gazeConnectionStatus" />

        <!-- Gaze cursor: hidden by default (she may chase it); setting or key G shows it -->
        <EyeTrackingGaze
          v-if="showGazeCursor && gazePoint && isConnected"
          :gaze-point="gazePoint"
          :tracking-data="trackingData"
          :is-connected="isConnected"
          :is-frozen="false"
          :show-coordinates="false"
          :is-searching="isSearching"
        />
      </div>
    </div>

    <!-- Feedback Form Modal -->
    <SessionFeedbackForm
      v-if="showFeedbackForm"
      @submit="submitFeedback"
      @skip="skipFeedback"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount, inject, watch, type Ref } from 'vue';
import { useI18n } from 'vue-i18n';
import EyeTrackingGaze from '../components/EyeTrackingGaze.vue';
import GazeConnectionAlert from '../components/GazeConnectionAlert.vue';
import { useEyeTracking } from '../composables/useEyeTracking';
import { useCalibration } from '../composables/useCalibration';
import { useSTTEvents } from '../composables/useSTTEvents';
import { useDwellSelection } from '../composables/useDwellSelection';
import { useCaptureStatus } from '../composables/useCaptureStatus';
import { useCaptureSounds } from '../composables/useCaptureSounds';
import { useGridSettings } from '../composables/useGridSettings';
import { playSelectionSound, unlockCalibrationAudio } from '../utils/calibrationSound';
import { dwellCellClasses } from '../utils/dwellCell';
import CaptureStatusIndicator from '../components/CaptureStatusIndicator.vue';
import CaregiverTranscript from '../components/CaregiverTranscript.vue';
import DwellCellFill from '../components/DwellCellFill.vue';
import DwellRing from '../components/DwellRing.vue';
import SessionFeedbackForm from '../components/SessionFeedbackForm.vue';
import { configAPI, keyboardAPI, keyboardLayoutsAPI, speechToTextAPI, usersAPI } from '../services/api';
import { safeExitFullscreen } from '../utils/fullscreen';
import type { KeyboardLayoutRead } from '../types/api';

const { t } = useI18n();

// Inject fullscreen state from App.vue
const isCommunicationFullscreenApp = inject<Ref<boolean>>('isCommunicationFullscreen', ref(false));

// State
const isFullscreen = ref(false);
const isActive = ref(false);
const isLoading = ref(false);
const isSearching = ref(false);
const error = ref<string | null>(null);
const currentText = ref('');
/** Keyboard session (session_type=keyboard on backend), same pattern as Communicate. */
const sessionId = ref<number | null>(null);
const stepNumber = ref(0);

// Feedback form
const showFeedbackForm = ref(false);
const pendingFeedbackSessionId = ref<number | null>(null);
/** Tracks whether the last user action was a key (# / letter) or a word (predictive / layout word) for bar composition rules. */
const lastUserInputKind = ref<'key' | 'word' | null>(null);
const predictiveWords = ref<string[]>([]);
const lastTranscription = ref('');
/** Caregiver sentences of this session, oldest first. */
const caregiverTranscripts = ref<string[]>([]);

const keyboardLayouts = ref<KeyboardLayoutRead[]>([]);
const selectedLayoutId = ref<number | null>(null);
const layoutError = ref<string | null>(null);

const sortedKeyboardLayouts = computed(() =>
  [...keyboardLayouts.value].sort((a, b) => {
    const ao = a.sort_order ?? 0;
    const bo = b.sort_order ?? 0;
    if (ao !== bo) return ao - bo;
    return a.id - b.id;
  }),
);

const selectedLayout = computed(() =>
  keyboardLayouts.value.find((layout) => layout.id === selectedLayoutId.value) ?? null,
);
const layoutRows = computed(() => selectedLayout.value?.rows ?? 5);
const layoutColumns = computed(() => selectedLayout.value?.columns ?? 5);
const predictiveCount = computed(() =>
  Math.min(selectedLayout.value?.predictive_cells ?? 0, 5),
);
const layoutCellsMatrix = computed(() => {
  const rows = selectedLayout.value?.rows ?? 5;
  const columns = layoutColumns.value;
  const existing = selectedLayout.value?.cells || [];
  const matrix: string[][] = [];
  for (let r = 0; r < rows; r += 1) {
    const row: string[] = [];
    for (let c = 0; c < columns; c += 1) {
      row.push(existing[r]?.[c] ?? '');
    }
    matrix.push(row);
  }
  return matrix;
});
const rowIndices = computed(() => Array.from({ length: layoutRows.value }, (_, i) => i));
const colIndices = computed(() => Array.from({ length: layoutColumns.value }, (_, i) => i));
const predictiveIndices = computed(() => Array.from({ length: predictiveCount.value }, (_, i) => i));

// Dwell selection settings (Setup > Eye tracking), as on the communication grid
const {
  dwellMs,
  dwellGraceMs,
  selectionCooldownMs,
  dwellStartDelayMs,
  dwellFeedback,
  selectionSound,
  captureSound,
  showGazeCursor,
  load: loadConfig,
} = useGridSettings();

const getPredictiveCellIndex = (col: number) => col;
const getLayoutCellIndex = (row: number, col: number) =>
  predictiveCount.value + row * layoutColumns.value + col;

const getLayoutCellValue = (row: number, col: number) =>
  layoutCellsMatrix.value[row]?.[col] ?? '';

/** Strip leading # for on-screen labels only (config keeps # for backend / prompts / history). */
const stripKeyDisplayPrefix = (value: string): string => {
  const t = value.trim();
  return t.startsWith('#') ? t.slice(1) : t;
};

/** Display text for layout cells and predictive row (no # prefix). */
const formatKeyDisplay = (value: string): string => {
  const inner = stripKeyDisplayPrefix(value);
  if (!inner) {
    return '';
  }
  return inner.length === 1 ? inner.toUpperCase() : inner;
};

/**
 * Top-bar display for user composition: <C><O> → CO; # tokens lose #; spaces preserved between words.
 */
const formatUserKeyboardDisplay = (raw: string): string => {
  if (!raw || !raw.trim()) {
    return '';
  }
  let s = raw.replace(/<([A-Za-z])>/g, (_, ch: string) => ch.toUpperCase());
  const tokens = s.split(/\s+/).filter(Boolean);
  return tokens.map((t) => stripKeyDisplayPrefix(t)).join(' ');
};

const userKeyboardDisplay = computed(() => formatUserKeyboardDisplay(currentText.value));

const getLayoutCellDisplay = (row: number, col: number) =>
  formatKeyDisplay(getLayoutCellValue(row, col));

/** Text of a cell (predictive word or layout key); '' when the cell is empty. */
const cellValue = (cellIndex: number): string => {
  if (cellIndex < predictiveCount.value) return predictiveWords.value[cellIndex] ?? '';
  const layoutIndex = cellIndex - predictiveCount.value;
  const row = Math.floor(layoutIndex / layoutColumns.value);
  const col = layoutIndex % layoutColumns.value;
  return getLayoutCellValue(row, col);
};

const cellHasValue = (cellIndex: number): boolean => stripKeyDisplayPrefix(cellValue(cellIndex)) !== '';

type ActivationMode = 'click' | 'gaze_dwell';

/** Type what the cell holds: predictive sentence, layout word / #key, or a single letter. */
const activateCell = (cellIndex: number, mode: ActivationMode, dwellTimeMs: number | null) => {
  const raw = cellValue(cellIndex);
  const inner = stripKeyDisplayPrefix(raw);
  if (!inner) return;
  if (cellIndex < predictiveCount.value) {
    void selectWordFromPredictive(raw, mode, dwellTimeMs);
  } else if (inner.length === 1) {
    void selectLetter(inner, mode, dwellTimeMs);
  } else {
    void selectWordFromLayout(raw, mode, dwellTimeMs);
  }
};

// Eye tracking
const { calibrationCoefficients } = useCalibration();
const {
  gazePoint,
  trackingData,
  isConnected,
  connectionStatus: gazeConnectionStatus,
  calibrationCoefficients: trackingCalibrationCoefficients,
  isFullscreen: trackingIsFullscreen,
  updateWindowPosition,
  updateHeaderHeight,
} = useEyeTracking({ 
  skipCalibration: false,
  calibrationCoefficients: calibrationCoefficients.value,
  isFullscreen: isFullscreen
});

const {
  connectionStatus: sttConnectionStatus,
  partialText,
  audioLevel,
  isCapturePaused,
  error: sttError,
  on: onSTTEvent,
  connect: connectSTT,
  disconnect: disconnectSTT,
} = useSTTEvents({ autoConnect: false });

watch(sttError, (value) => {
  if (value) {
    error.value = value;
  }
});

// Microphone state shown to the caregiver, as on the communication grid
const capture = useCaptureStatus({
  active: isActive,
  connection: sttConnectionStatus,
  capturePaused: isCapturePaused,
  processing: isSearching,
  audioLevel,
});
useCaptureSounds(capture.status, captureSound);

/** The keys wait while the caregiver speaks and while new predictions are generated. */
const gridLocked = computed(() => isSearching.value || capture.status.value === 'speech');

const dwell = useDwellSelection({
  dwellMs,
  graceMs: dwellGraceMs,
  cooldownMs: selectionCooldownMs,
  startDelayMs: dwellStartDelayMs,
  onSelect: (cellIndex, actualDwellMs) => {
    if (!cellHasValue(cellIndex)) return;
    if (selectionSound.value) playSelectionSound();
    activateCell(cellIndex, 'gaze_dwell', actualDwellMs);
  },
});

// Update calibration coefficients in eye tracking when they change
watch(calibrationCoefficients, (newCoefficients) => {
  if (trackingCalibrationCoefficients) {
    trackingCalibrationCoefficients.value = newCoefficients;
  }
}, { immediate: true });

// Watch isFullscreen to update trackingIsFullscreen
watch(isFullscreen, (newValue) => {
  if (trackingIsFullscreen) {
    trackingIsFullscreen.value = newValue;
  }
});

// Grid refs
const gridContainer = ref(null);
const keysGrid = ref<HTMLElement | null>(null);

// Computed styles
const gridContainerStyle = computed(() => {
  if (isFullscreen.value) {
    return {
      position: 'fixed',
      top: 0,
      left: 0,
      width: '100vw',
      height: '100vh',
      zIndex: 1000,
    };
  }
  return {};
});

const keyboardGridStyle = computed(() => {
  const totalRows = layoutRows.value + (predictiveCount.value > 0 ? 1 : 0);
  return {
    gap: '1rem',
    gridTemplateRows: `repeat(${Math.max(totalRows, 1)}, minmax(0, 1fr))`,
    height: '100%',
  };
});

const predictiveGridStyle = computed(() => ({
  gap: '1rem',
  gridTemplateColumns: `repeat(${predictiveCount.value}, minmax(0, 1fr))`,
  gridTemplateRows: 'repeat(1, minmax(0, 1fr))',
  height: '100%',
  gridRow: '1 / 2',
}));

const layoutGridStyle = computed(() => ({
  gap: '1rem',
  gridTemplateColumns: `repeat(${layoutColumns.value}, minmax(0, 1fr))`,
  gridTemplateRows: `repeat(${layoutRows.value}, minmax(0, 1fr))`,
  height: '100%',
  gridRow: predictiveCount.value > 0 ? '2 / -1' : '1 / -1',
}));

const cellStyle = computed(() => {
  if (isFullscreen.value) {
    // Cells fill their grid rows: the grid takes the height left under the top bar.
    return { minHeight: 0 };
  }
  return {
    minHeight: '80px',
    height: '80px',
  };
});

const isCellHighlighted = (cellIndex: number) => dwell.gazeCell.value === cellIndex;

const getCellProgress = (cellIndex: number) => dwell.progress.value[cellIndex] ?? 0;

/** Progress shown by the gaze ring (option "ring"). */
const ringProgress = computed(() => dwell.leadingProgress());

const getCellClasses = (cellIndex: number) => {
  if (!cellHasValue(cellIndex)) {
    return 'border-4 border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 cursor-default';
  }
  return dwellCellClasses({
    selected: dwell.selectedCell.value === cellIndex,
    highlighted: isCellHighlighted(cellIndex),
    locked: gridLocked.value,
  });
};

/** Key under the gaze (with a value), or null. */
const cellUnderGaze = (): number | null => {
  if (!isConnected.value || !gazePoint.value || !keysGrid.value) return null;
  if (trackingData.value && trackingData.value.valid === false) return null;
  const { x, y } = gazePoint.value;
  for (const el of keysGrid.value.querySelectorAll<HTMLElement>('[data-cell]')) {
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) continue;
    if (x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom) {
      const cellIndex = Number(el.dataset.cell);
      return cellHasValue(cellIndex) ? cellIndex : null;
    }
  }
  return null;
};

// One dwell update per animation frame while the session runs (smooth fill).
let dwellFrame: number | null = null;
const dwellLoop = (now: number) => {
  if (gridLocked.value || !isActive.value || !isFullscreen.value) {
    dwell.reset();
  } else {
    dwell.update(cellUnderGaze(), now);
  }
  dwellFrame = requestAnimationFrame(dwellLoop);
};

const stopDwelling = () => {
  dwell.reset();
};

const selectCellByClick = (cellIndex: number) => {
  if (gridLocked.value || !cellHasValue(cellIndex)) return;
  dwell.markSelected(cellIndex);
  if (selectionSound.value) playSelectionSound();
  activateCell(cellIndex, 'click', null);
};

/** Caregiver shortcut during a session: key G shows / hides the gaze cursor. */
const handleKeydown = (event: KeyboardEvent) => {
  if (!isActive.value || event.ctrlKey || event.altKey || event.metaKey) return;
  const target = event.target as HTMLElement | null;
  if (target && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))) return;
  if (event.key === 'g' || event.key === 'G') {
    event.preventDefault();
    showGazeCursor.value = !showGazeCursor.value;
  }
};

watch(isConnected, (connected) => {
  if (!connected) stopDwelling();
});

// New predictions: every key starts again from zero
watch(predictiveWords, () => {
  stopDwelling();
});

const recordKeyboardStepSelection = async (selectedText: string, activationMode: 'click' | 'gaze_dwell' = 'click', dwellTimeMs: number | null = null) => {
  if (!sessionId.value || stepNumber.value < 1 || !selectedText) {
    return;
  }
  try {
    await keyboardAPI.recordStepSelection({
      session_id: sessionId.value,
      step_number: stepNumber.value,
      selected_text: selectedText,
      activation_mode: activationMode,
      dwell_time_ms: dwellTimeMs,
    });
  } catch (err) {
    console.error('Error recording keyboard session step selection:', err);
  }
};

// Load predictive words from backend (increments step when session active, persists step like Communicate)
const loadPredictiveWords = async (triggeredBy: 'user' | 'caregiver' | null = null) => {
  isSearching.value = true;
  stopDwelling();
  try {
    const userId = localStorage.getItem('selectedUserId') ? parseInt(localStorage.getItem('selectedUserId')) : null;
    const caregiverId = localStorage.getItem('selectedCaregiverId') ? parseInt(localStorage.getItem('selectedCaregiverId')) : null;

    if (sessionId.value) {
      stepNumber.value += 1;
    }

    const conversationHistory: { role: string; content: string }[] = [];
    const caregiverLine = (lastTranscription.value ?? '').trim();
    const userText = formatUserKeyboardDisplay(currentText.value);

    if (triggeredBy === 'user') {
      if (caregiverLine) conversationHistory.push({ role: 'caregiver', content: caregiverLine });
      if (userText) conversationHistory.push({ role: 'user', content: userText });
    } else if (triggeredBy === 'caregiver') {
      if (userText) conversationHistory.push({ role: 'user', content: userText });
      if (caregiverLine) conversationHistory.push({ role: 'caregiver', content: caregiverLine });
    } else {
      if (caregiverLine) conversationHistory.push({ role: 'caregiver', content: caregiverLine });
      if (userText) conversationHistory.push({ role: 'user', content: userText });
    }

    const response = await keyboardAPI.predictions({
      current_text: currentText.value,
      user_id: userId,
      caregiver_id: caregiverId,
      conversation_history: conversationHistory,
      session_id: sessionId.value,
      step_number: sessionId.value ? stepNumber.value : null,
    });

    const words = (response as { words?: string[] }).words || [];
    predictiveWords.value = words.slice(0, predictiveCount.value);
    if (predictiveWords.value.length > 0) capture.choicesReady();
  } catch (err) {
    console.error('Error loading predictive words:', err);
    predictiveWords.value = [];
  } finally {
    isSearching.value = false;
  }
};

const loadKeyboardLayouts = async () => {
  try {
    layoutError.value = null;
    keyboardLayouts.value = await keyboardLayoutsAPI.list();
    const sorted = sortedKeyboardLayouts.value;
    if (!selectedLayoutId.value && sorted.length > 0) {
      selectedLayoutId.value = sorted[0].id;
    } else if (
      selectedLayoutId.value != null &&
      sorted.length > 0 &&
      !sorted.some((l) => l.id === selectedLayoutId.value)
    ) {
      selectedLayoutId.value = sorted[0].id;
    }
  } catch (err) {
    layoutError.value = err instanceof Error ? err.message : t('keyboard.layoutError');
  }
};

// Predictive cell: replace the whole bar with the chosen sentence; then it counts as a "word" input.
const selectWordFromPredictive = async (word: string, mode: ActivationMode, dwellTimeMs: number | null) => {
  const t = word.trim();
  await recordKeyboardStepSelection(t, mode, dwellTimeMs);
  currentText.value = t;
  lastUserInputKind.value = 'word';
  await loadPredictiveWords('user');

  if (!t.startsWith('#')) {
    await playTTS(word);
  }
};

// Layout cell: word (no #) appends with a space; #… key appends only if previous input was also a key, else replaces line.
const selectWordFromLayout = async (raw: string, mode: ActivationMode, dwellTimeMs: number | null) => {
  const t = raw.trim();
  await recordKeyboardStepSelection(t, mode, dwellTimeMs);
  if (t.startsWith('#')) {
    if (lastUserInputKind.value === 'key') {
      currentText.value = (currentText.value + ' ' + t).trim();
    } else {
      currentText.value = t;
    }
    lastUserInputKind.value = 'key';
  } else {
    currentText.value = (currentText.value + ' ' + t).trim();
    lastUserInputKind.value = 'word';
  }
  await loadPredictiveWords('user');

  if (!t.startsWith('#')) {
    await playTTS(raw);
  }
};

// Single-letter key: concatenate to previous keys only if last input was a key; otherwise clear and show this letter only.
const selectLetter = async (letter: string, mode: ActivationMode, dwellTimeMs: number | null) => {
  const keyToken = `<${letter.toUpperCase()}>`;
  await recordKeyboardStepSelection(`#${letter.toUpperCase()}`, mode, dwellTimeMs);
  if (lastUserInputKind.value === 'key') {
    currentText.value = currentText.value + keyToken;
  } else {
    currentText.value = keyToken;
  }
  lastUserInputKind.value = 'key';
  await loadPredictiveWords('user');
};

// Play TTS (strip leading # for speech only; composed text keeps # for backend / sessions)
const playTTS = async (text) => {
  try {
    const toSpeak = stripKeyDisplayPrefix(text || '');
    if (!toSpeak) {
      return;
    }
    await keyboardAPI.tts({
      text: toSpeak,
    });
    
    // Audio is played in the backend, so we don't need to play it here
    // This prevents double playback/echo
    console.log('Audio is being played in the backend');
  } catch (err) {
    console.error('Error generating TTS:', err);
  }
};

// Play audio (similar to Communicate page)
const playAudio = async (audioBase64) => {
  if (!audioBase64) return;
  
  const wasSTTActive = isActive.value;
  
  if (wasSTTActive) {
    try {
      await speechToTextAPI.stop();
    } catch (err) {
      console.error('Error stopping STT for TTS playback:', err);
    }
  }
  
  try {
    const audioData = atob(audioBase64);
    const arrayBuffer = new ArrayBuffer(audioData.length);
    const uint8Array = new Uint8Array(arrayBuffer);
    for (let i = 0; i < audioData.length; i++) {
      uint8Array[i] = audioData.charCodeAt(i);
    }
    
    let mimeType = 'audio/mpeg';
    if (uint8Array[0] === 0x52 && uint8Array[1] === 0x49 && uint8Array[2] === 0x46 && uint8Array[3] === 0x46) {
      mimeType = 'audio/wav';
    } else if (uint8Array[0] === 0xFF && (uint8Array[1] === 0xFB || uint8Array[1] === 0xF3)) {
      mimeType = 'audio/mpeg';
    }
    
    const blob = new Blob([arrayBuffer], { type: mimeType });
    const audioUrl = URL.createObjectURL(blob);
    const audio = new Audio(audioUrl);
    audio.volume = 1.0;
    
    audio.addEventListener('ended', async () => {
      URL.revokeObjectURL(audioUrl);
      if (wasSTTActive) {
        await resumeSTT();
      }
    });
    
    audio.addEventListener('error', async () => {
      if (wasSTTActive) {
        await resumeSTT();
      }
    });
    
    await audio.play();
  } catch (err) {
    console.error('Error playing audio:', err);
    if (wasSTTActive) {
      await resumeSTT();
    }
  }
};

// Resume STT
const resumeSTT = async () => {
  try {
    await speechToTextAPI.start();
    isActive.value = true;
    connectSTT();
  } catch (err) {
    console.error('Error resuming STT:', err);
  }
};

// Toggle communication
const toggleCommunication = async () => {
  if (isActive.value) {
    await stopCommunication();
  } else {
    await startCommunication();
  }
};

// Only recognized words mean the caregiver speaks (voice activity also fires on room noise).
onSTTEvent('transcription_partial', (event) => capture.speechActivity(event.data.text));

onSTTEvent('transcription', (event) => {
  capture.speechEnded();
  const transcribedText = event.data.text;
  lastTranscription.value = transcribedText;
  caregiverTranscripts.value.push(transcribedText.trim());
  loadPredictiveWords('caregiver');
});

onSTTEvent('error', (event) => {
  capture.speechEnded();
  error.value = event.data.error;
});

// Start communication
const startCommunication = async () => {
  unlockCalibrationAudio(); // the start click unlocks Web Audio for the selection / capture sounds
  isLoading.value = true;
  error.value = null;

  try {
    const userIdValue = localStorage.getItem('selectedUserId');
    const caregiverIdValue = localStorage.getItem('selectedCaregiverId');
    const userId = userIdValue ? Number.parseInt(userIdValue, 10) : null;
    const caregiverId = caregiverIdValue ? Number.parseInt(caregiverIdValue, 10) : null;

    try {
      let prompt: string | null = null;
      let llmModel: string | null = null;
      let temperature: number | null = null;
      let userNotes: string | null = null;
      const layoutName = selectedLayout.value?.name || null;
      try {
        const cfg = await configAPI.get() as Record<string, unknown>;
        prompt = (cfg.keyboard_prompt as string) || null;
        llmModel = (cfg.model as string) || null;
        temperature = (cfg.temperature as number) ?? null;
      } catch { /* config fetch optional */ }
      if (userId) {
        try {
          const user = await usersAPI.get(userId) as Record<string, unknown>;
          userNotes = (user.notes as string) || null;
        } catch { /* user fetch optional */ }
      }
      const created = await keyboardAPI.createSession({
        user_id: userId,
        caregiver_id: caregiverId,
        prompt,
        llm_model: llmModel,
        temperature,
        user_notes: userNotes,
        keyboard_layout_name: layoutName,
      });
      sessionId.value = created.id || null;
      stepNumber.value = 0;
    } catch (sessionErr) {
      console.error('Error creating keyboard session:', sessionErr);
      sessionId.value = null;
      stepNumber.value = 0;
    }

    await speechToTextAPI.start();
    isActive.value = true;

    isCommunicationFullscreenApp.value = true;

    await enterFullscreen();

    connectSTT();

    await loadPredictiveWords();
  } catch (err) {
    console.error('Error starting communication:', err);
    error.value = t('keyboard.error');
    isActive.value = false;
    isCommunicationFullscreenApp.value = false;
    sessionId.value = null;
    stepNumber.value = 0;
  } finally {
    isLoading.value = false;
  }
};

// Stop communication
const stopCommunication = async () => {
  stopDwelling();
  isLoading.value = true;
  error.value = null;

  try {
    await speechToTextAPI.stop();
    isActive.value = false;
    disconnectSTT();
    caregiverTranscripts.value = [];

    if (sessionId.value) {
      const endedSessionId = sessionId.value;
      try {
        await keyboardAPI.updateSession(endedSessionId, {
          ended_at: new Date().toISOString(),
        });
      } catch (sessionErr) {
        console.error('Error ending keyboard session:', sessionErr);
      }
      sessionId.value = null;
      stepNumber.value = 0;

      isCommunicationFullscreenApp.value = false;
      exitFullscreen();

      pendingFeedbackSessionId.value = endedSessionId;
      showFeedbackForm.value = true;
    } else {
      isCommunicationFullscreenApp.value = false;
      exitFullscreen();
    }
  } catch (err) {
    console.error('Error stopping communication:', err);
    error.value = t('keyboard.error');
  } finally {
    isLoading.value = false;
  }
};

const submitFeedback = async (feedback: Record<string, unknown>) => {
  if (pendingFeedbackSessionId.value) {
    try {
      await keyboardAPI.updateSession(pendingFeedbackSessionId.value, { feedback });
    } catch (err) {
      console.error('Error saving feedback:', err);
    }
  }
  showFeedbackForm.value = false;
  pendingFeedbackSessionId.value = null;
};

const skipFeedback = () => {
  showFeedbackForm.value = false;
  pendingFeedbackSessionId.value = null;
};

// Fullscreen functions
const enterFullscreen = async () => {
  try {
    const element = document.documentElement;
    if (element.requestFullscreen) {
      await element.requestFullscreen();
    } else if (element.webkitRequestFullscreen) {
      await element.webkitRequestFullscreen();
    } else if (element.msRequestFullscreen) {
      await element.msRequestFullscreen();
    }
    isFullscreen.value = true;
  } catch (error) {
    console.warn('Could not enter fullscreen mode:', error);
    isFullscreen.value = false;
  }
};

const exitFullscreen = () => {
  void safeExitFullscreen();
  isFullscreen.value = false;
};

// Handle fullscreen changes
const handleFullscreenChange = () => {
  const doc = document as Document & {
    webkitFullscreenElement?: Element | null
    msFullscreenElement?: Element | null
  };
  if (!doc.fullscreenElement && !doc.webkitFullscreenElement && !doc.msFullscreenElement) {
    if (isFullscreen.value) {
      stopCommunication();
    }
  }
};

let positionInterval = null;
let resizeHandler = null;

// Connect eye tracking on mount
onMounted(() => {
  connectSTT();
  loadConfig();
  loadKeyboardLayouts();
  
  // Initialize window position and header height
  updateWindowPosition();
  updateHeaderHeight();
  
  // Update window position periodically (in case window is moved)
  positionInterval = setInterval(() => {
    updateWindowPosition();
    updateHeaderHeight();
  }, 1000);
  
  // Also update on window resize/move events
  resizeHandler = () => {
    updateWindowPosition();
    updateHeaderHeight();
  };
  window.addEventListener('resize', resizeHandler);
  
  // Gaze dwell: checked on every animation frame
  dwellFrame = requestAnimationFrame(dwellLoop);

  // Key G shows / hides the gaze cursor during a session
  window.addEventListener('keydown', handleKeydown);
  
  // Handle fullscreen changes
  document.addEventListener('fullscreenchange', handleFullscreenChange);
  document.addEventListener('webkitfullscreenchange', handleFullscreenChange);
  document.addEventListener('msfullscreenchange', handleFullscreenChange);
});

onBeforeUnmount(() => {
  stopDwelling();
  if (dwellFrame !== null) {
    cancelAnimationFrame(dwellFrame);
    dwellFrame = null;
  }
  dwell.dispose();
  window.removeEventListener('keydown', handleKeydown);
  if (positionInterval) {
    clearInterval(positionInterval);
    positionInterval = null;
  }
  if (resizeHandler) {
    window.removeEventListener('resize', resizeHandler);
    resizeHandler = null;
  }
  disconnectSTT();
  if (isFullscreen.value) {
    exitFullscreen();
    isCommunicationFullscreenApp.value = false;
  }
  
  // Remove fullscreen event listeners
  document.removeEventListener('fullscreenchange', handleFullscreenChange);
  document.removeEventListener('webkitfullscreenchange', handleFullscreenChange);
  document.removeEventListener('msfullscreenchange', handleFullscreenChange);
});
</script>

