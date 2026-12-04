<template>
  <div :class="['min-h-screen bg-gradient-to-br from-primary-50 via-white to-primary-50 dark:from-gray-900 dark:via-gray-800 dark:to-gray-900', isFullscreen ? 'p-0' : 'p-8']">
    <div :class="['mx-auto', isFullscreen ? 'w-full h-screen' : 'max-w-6xl']">
      <!-- Header (hidden in fullscreen) -->
      <h1 v-if="!isFullscreen" class="text-4xl font-bold text-gray-900 dark:text-white mb-8">{{ $t('sidebar.communicate') }}</h1>

      <!-- Speech-to-Text Control Panel (hidden in fullscreen) -->
      <div v-if="!isFullscreen" class="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6 mb-6">
        <div class="flex flex-col gap-5">
          <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
            <div class="min-w-0 flex-1">
              <h2 class="text-xl font-semibold text-gray-900 dark:text-white mb-1">
                {{ $t('communicate.speechToText') }}
              </h2>
              <p class="text-gray-600 dark:text-gray-400 text-sm">
                {{ $t('communicate.speechToTextDescription') }}
              </p>
            </div>
            <button
              @click="toggleSpeechToText"
              :disabled="isLoading"
              :class="[
                'shrink-0 px-8 py-4 rounded-xl text-lg font-semibold transition-all duration-200 touch-manipulation min-h-[3.25rem] sm:self-center',
                isActive
                  ? 'bg-red-600 hover:bg-red-700 text-white'
                  : 'bg-primary-600 hover:bg-primary-700 text-white',
                isLoading ? 'opacity-50 cursor-not-allowed' : ''
              ]"
            >
              <span v-if="isLoading">{{ $t('communicate.loading') }}</span>
              <span v-else-if="isActive">{{ $t('communicate.stop') }}</span>
              <span v-else>{{ $t('communicate.start') }}</span>
            </button>
          </div>

          <!-- Choice display: text only vs AAC (touch-friendly) -->
          <div>
            <p class="text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('communicate.aacDisplayLabel') }}
            </p>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-3xl">
              <button
                type="button"
                @click="aacMode = false"
                class="rounded-xl border-2 px-5 py-4 text-left transition-all min-h-[4rem] touch-manipulation active:scale-[0.99]"
                :class="!aacMode
                  ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/25 ring-2 ring-primary-400/40'
                  : 'border-gray-200 dark:border-gray-600 bg-white dark:bg-gray-700 hover:border-primary-300 dark:hover:border-primary-600'"
              >
                <span class="text-lg font-semibold text-gray-900 dark:text-white">{{ $t('communicate.aacTextOnly') }}</span>
              </button>
              <button
                type="button"
                @click="aacMode = true"
                class="rounded-xl border-2 px-5 py-4 text-left transition-all min-h-[4rem] touch-manipulation active:scale-[0.99]"
                :class="aacMode
                  ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/25 ring-2 ring-primary-400/40'
                  : 'border-gray-200 dark:border-gray-600 bg-white dark:bg-gray-700 hover:border-primary-300 dark:hover:border-primary-600'"
              >
                <span class="text-lg font-semibold text-gray-900 dark:text-white">{{ $t('communicate.aacPictograms') }}</span>
              </button>
            </div>
          </div>

          <!-- Number of choice cells (also keys 2 / 4 / 6 / 8 during a session) -->
          <div>
            <p id="choice-count-label" class="text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('communicate.choiceCountLabel') }}
            </p>
            <div
              role="radiogroup"
              aria-labelledby="choice-count-label"
              class="grid grid-cols-2 sm:grid-cols-4 gap-3 max-w-3xl"
            >
              <button
                v-for="count in CHOICE_COUNTS"
                :key="count"
                type="button"
                role="radio"
                :aria-checked="choiceCount === count"
                class="rounded-xl border-2 px-5 py-4 text-center transition-all min-h-[4rem] touch-manipulation active:scale-[0.99]"
                :class="choiceCount === count
                  ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/25 ring-2 ring-primary-400/40'
                  : 'border-gray-200 dark:border-gray-600 bg-white dark:bg-gray-700 hover:border-primary-300 dark:hover:border-primary-600'"
                @click="setChoiceCount(count)"
              >
                <span class="text-lg font-semibold text-gray-900 dark:text-white">
                  {{ $t('communicate.choiceCountOption', { count }) }}
                </span>
              </button>
            </div>
            <p class="mt-2 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('communicate.choiceCountHint') }}
            </p>
          </div>
        </div>

        <!-- Status Messages -->
        <div v-if="error" class="mt-4 p-4 bg-red-100 dark:bg-red-900/30 border border-red-300 dark:border-red-700 rounded-lg">
          <p class="text-red-800 dark:text-red-200 text-sm">{{ error }}</p>
        </div>

        <div v-if="successMessage" class="mt-4 p-4 bg-green-100 dark:bg-green-900/30 border border-green-300 dark:border-green-700 rounded-lg">
          <p class="text-green-800 dark:text-green-200 text-sm">{{ successMessage }}</p>
        </div>
      </div>

      <!-- 3x3 Grid Layout -->
      <div
        ref="gridContainer"
        :class="['bg-white dark:bg-gray-800', isFullscreen ? 'h-screen w-screen rounded-none overflow-hidden flex flex-col' : 'rounded-xl shadow-lg p-6']"
        :style="gridContainerStyle"
      >
        <div
          ref="gridInner"
          :class="['grid grid-cols-3', isFullscreen ? 'flex-1 w-full p-6' : 'max-w-4xl mx-auto']"
          :style="gridStyle"
        >
          <template v-for="n in 9" :key="n">
            <!-- Center: sentence being built + caregiver transcriptions -->
            <div
              v-if="n === 5"
              class="border border-gray-300 dark:border-gray-600 rounded-lg flex flex-col items-center justify-center bg-gray-50 dark:bg-gray-800/50 p-4"
              :class="{ 'cursor-pointer': isFullscreen }"
              :style="cellStyle"
              @click="isFullscreen && stopCommunication()"
            >
              <div class="flex flex-col w-full h-full min-h-0 gap-2">
                <!-- Microphone state for the caregiver: outside the selectable cells -->
                <CaptureStatusIndicator
                  :status="capture.status.value"
                  :paused-reason="capture.pausedReason.value"
                  :level="audioLevel"
                  :silence-remaining="capture.silenceRemaining.value"
                  class="shrink-0"
                />

                <!-- What the caregiver says, live, then the latest sentence -->
                <CaregiverTranscript
                  :history="transcriptionHistory"
                  :partial="partialText"
                  class="shrink"
                />

                <!-- User's Text (from selected choices) - Last sentence large, previous 2 smaller -->
                <div
                  :class="[
                    'flex flex-col flex-1 min-h-0 justify-center items-center text-center',
                    (transcriptionHistory.length > 0 || partialText) && 'pt-2 border-t border-gray-300 dark:border-gray-600',
                  ]"
                >
                  <div v-if="textLines.length > 0" class="space-y-1">
                    <!-- Previous sentences (last 2, excluding the last one) - smaller and lighter -->
                    <div
                      v-for="(line, index) in textLines.slice(0, -1).slice(-2)"
                      :key="`prev-${index}`"
                      class="break-words text-lg font-normal text-gray-400 dark:text-gray-500"
                    >
                      {{ line }}
                    </div>
                    <!-- Last sentence - large and bold -->
                    <div class="break-words text-3xl font-semibold text-gray-900 dark:text-white">
                      {{ textLines[textLines.length - 1] }}
                    </div>
                  </div>
                  <div v-else class="text-gray-400 dark:text-gray-500 text-xl italic">
                    {{ $t('communicate.noText') }}
                  </div>
                </div>
              </div>
            </div>

            <!-- Choice cell: 1. highlight on gaze entry, 2. progressive fill, 3. pop on selection -->
            <button
              v-else-if="shouldShowCell(n)"
              type="button"
              :data-cell="n"
              :aria-label="getChoiceForCell(n)?.text || undefined"
              :disabled="gridLocked"
              :title="gridLocked ? $t('communicate.capture.gridLocked') : undefined"
              :class="[
                'rounded-lg flex flex-col items-center justify-center transition-[color,background-color,border-color,opacity,filter] duration-200 relative overflow-hidden',
                gridLocked ? 'cursor-not-allowed opacity-40 grayscale' : 'cursor-pointer',
                getCellClasses(n),
              ]"
              :style="cellStyle"
              @click="selectCellByClick(n)"
            >
              <!-- Dwell progress: fills the whole cell (visible in peripheral vision) -->
              <span
                v-if="dwellFeedback === 'fill_bottom' && getCellProgress(n) > 0"
                aria-hidden="true"
                class="absolute inset-x-0 bottom-0 pointer-events-none bg-primary-400/45 dark:bg-primary-500/45"
                :style="{ height: `${getCellProgress(n) * 100}%` }"
              ></span>
              <span
                v-else-if="dwellFeedback === 'fill_center' && getCellProgress(n) > 0"
                aria-hidden="true"
                class="absolute inset-0 pointer-events-none bg-primary-400/45 dark:bg-primary-500/45"
                :style="{ clipPath: `circle(${getCellProgress(n) * 71}% at 50% 50%)` }"
              ></span>
              <span class="relative z-10 w-full h-full">
                <ChoiceCell :choice="getChoiceForCell(n)" :is-highlighted="isCellHighlighted(n)" />
              </span>
            </button>
            <div v-else :style="cellStyle"></div>
          </template>
        </div>
      </div>

      <!-- Dwell ring around the gaze point (option "ring") -->
      <svg
        v-if="dwellFeedback === 'ring' && gazePoint && ringProgress > 0"
        aria-hidden="true"
        class="fixed z-50 w-24 h-24 -translate-x-1/2 -translate-y-1/2 pointer-events-none transition-[left,top] duration-75 ease-linear"
        :style="{ left: `${gazePoint.x}px`, top: `${gazePoint.y}px` }"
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
          :stroke-dasharray="`${ringProgress * 100} 100`"
          transform="rotate(-90 50 50)"
        />
      </svg>

      <GazeConnectionAlert :status="gazeConnectionStatus" />

      <!-- Gaze cursor: hidden by default (she may chase it); setting or key G shows it -->
      <EyeTrackingGaze
        v-if="showGazeCursor && gazePoint && isEyeTrackingConnected"
        :gaze-point="gazePoint"
        :tracking-data="trackingData"
        :is-connected="isEyeTrackingConnected"
        :is-frozen="false"
        :show-coordinates="false"
        :is-searching="isSearching"
      />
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
import { ref, computed, onMounted, onBeforeUnmount, watch, inject, type Ref } from 'vue';
import { useI18n } from 'vue-i18n';
import axios from 'axios';
import { useEyeTracking } from '../composables/useEyeTracking';
import { useCalibration } from '../composables/useCalibration';
import { useSTTEvents } from '../composables/useSTTEvents';
import { useDwellSelection } from '../composables/useDwellSelection';
import { useCaptureStatus, type CaptureStatus } from '../composables/useCaptureStatus';
import {
  playCaptureEndSound,
  playCaptureStartSound,
  playSelectionSound,
  unlockCalibrationAudio,
} from '../utils/calibrationSound';
import EyeTrackingGaze from '../components/EyeTrackingGaze.vue';
import GazeConnectionAlert from '../components/GazeConnectionAlert.vue';
import ChoiceCell from '../components/ChoiceCell.vue';
import CaptureStatusIndicator from '../components/CaptureStatusIndicator.vue';
import CaregiverTranscript from '../components/CaregiverTranscript.vue';
import SessionFeedbackForm from '../components/SessionFeedbackForm.vue';
import { communicationAPI, configAPI, sessionsAPI, speechToTextAPI, usersAPI } from '../services/api';
import { safeExitFullscreen } from '../utils/fullscreen';
import type { Choice } from '../types/api';

const { t } = useI18n();

// Fullscreen state
const isFullscreen = ref(false);
// Get communication fullscreen state from App.vue to hide sidebar
const isCommunicationFullscreenApp = inject<Ref<boolean>>('isCommunicationFullscreen', ref(false));

// Speech-to-text state
const isActive = ref(false);
const isLoading = ref(false);
const error = ref<string | null>(null);
const successMessage = ref<string | null>(null);
const transcriptions = ref<{ text: string; timestamp: Date }[]>([]);
const currentText = ref('');
const textLines = ref<string[]>([]);
const conversationHistory = ref<{ role: 'user' | 'caregiver'; content: string }[]>([]);
let successTimeout: ReturnType<typeof setTimeout> | null = null;
let fullscreenChangeHandlers: Array<{ event: string; handler: (event: Event) => void }> = [];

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

// AAC pictogram mode
const aacMode = ref(false);

// Number of choice cells in the grid (2 / 4 / 6 / 8), remembered between sessions
const CHOICE_COUNTS = [2, 4, 6, 8] as const;
type ChoiceCount = (typeof CHOICE_COUNTS)[number];
const CHOICE_COUNT_STORAGE_KEY = 'communicateChoiceCount';
const isChoiceCount = (value: number): value is ChoiceCount =>
  (CHOICE_COUNTS as readonly number[]).includes(value);
const storedChoiceCount = Number(localStorage.getItem(CHOICE_COUNT_STORAGE_KEY));
const choiceCount = ref<ChoiceCount>(isChoiceCount(storedChoiceCount) ? storedChoiceCount : 8);

// Searching state (backend generating choices)
const isSearching = ref(false);

// Microphone state shown to the caregiver (paused / listening / speech / processing / ready)
const capture = useCaptureStatus({
  active: isActive,
  connection: sttConnectionStatus,
  capturePaused: isCapturePaused,
  processing: isSearching,
  audioLevel,
});

const transcriptionHistory = computed(() => transcriptions.value.map((entry) => entry.text));

/**
 * The grid waits while the caregiver speaks and while new choices are generated: the
 * current ones are about to change, so a selection now would answer the wrong question.
 */
const gridLocked = computed(() => isSearching.value || capture.status.value === 'speech');

// A short sound when the capture of a sentence starts, a different one when it ends.
watch(capture.status, (status: CaptureStatus, previous: CaptureStatus) => {
  if (!captureSound.value) return;
  if (status === 'speech' && previous !== 'speech') {
    playCaptureStartSound();
  } else if (previous === 'speech' && status !== 'paused') {
    playCaptureEndSound();
  }
});

// AbortController for in-flight choices requests
let choicesAbortController: AbortController | null = null;

// Session tracking
const sessionId = ref<number | null>(null);
const stepNumber = ref(0);

// Feedback form
const showFeedbackForm = ref(false);
const pendingFeedbackSessionId = ref<number | null>(null);

// Eye tracking
const { calibrationCoefficients } = useCalibration();
const {
  isConnected: isEyeTrackingConnected,
  connectionStatus: gazeConnectionStatus,
  gazePoint,
  trackingData,
  calibrationCoefficients: trackingCalibrationCoefficients,
  isFullscreen: trackingIsFullscreen,
  toggleConnection: toggleEyeTrackingConnection,
  updateWindowPosition,
  updateHeaderHeight,
} = useEyeTracking({
  skipCalibration: false,
  calibrationCoefficients: calibrationCoefficients.value,
  isFullscreen: isFullscreen
});

// Choices from backend
const choices = ref<Choice[]>([]);

// Dwell selection settings (Setup > Eye tracking)
type DwellFeedback = 'fill_bottom' | 'fill_center' | 'ring';
const dwellTime = ref(2.0); // seconds
const dwellMs = computed(() => dwellTime.value * 1000);
const dwellGraceMs = ref(250);
const selectionCooldownMs = ref(750);
const dwellStartDelayMs = ref(300);
const dwellFeedback = ref<DwellFeedback>('fill_bottom');
const selectionSound = ref(true);
const captureSound = ref(true);
const showGazeCursor = ref(false);

const dwell = useDwellSelection({
  dwellMs,
  graceMs: dwellGraceMs,
  cooldownMs: selectionCooldownMs,
  startDelayMs: dwellStartDelayMs,
  onSelect: (cell, actualDwellMs) => {
    const choice = getChoiceForCell(cell);
    if (!choice) return;
    if (selectionSound.value) playSelectionSound();
    void selectChoice(choice, 'gaze_dwell', actualDwellMs);
  },
});

// Grid layout and scaling
const gridContainer = ref<HTMLElement | null>(null);
const gridInner = ref<HTMLElement | null>(null);
const displayScaleFactor = ref(1.0);
const gridGap = ref(24); // Gap between cells in pixels (increased from 16)

// Computed styles for grid and cells
const gridContainerStyle = computed(() => {
  // No special styling needed for container
  return {};
});

// With 2 cells only the middle row is used (left / center text / right): make it tall
// so the two targets are as large as possible for eye tracking.
const gridTemplateRows = computed(() =>
  choiceCount.value === 2
    ? 'minmax(0, 1fr) minmax(0, 3fr) minmax(0, 1fr)'
    : 'repeat(3, minmax(0, 1fr))'
);

const gridStyle = computed(() => {
  const gap = gridGap.value;
  if (isFullscreen.value) {
    return {
      gap: `${gap}px`,
      gridTemplateColumns: 'repeat(3, minmax(0, 1fr))',
      gridTemplateRows: gridTemplateRows.value,
      width: '100%',
      height: '100%',
    };
  }
  return {
    gap: `${gap}px`,
    gridTemplateRows: gridTemplateRows.value,
    aspectRatio: '4 / 3',
  };
});

const cellStyle = computed(() => ({
  minWidth: 0,
  minHeight: 0,
}));

// Cell position mapping based on number of choices
const getCellPositions = (count) => {
  const mappings = {
    2: [4, 6],
    3: [2, 4, 6],
    4: [1, 3, 7, 9],
    5: [1, 2, 3, 7, 9],
    6: [1, 2, 3, 7, 8, 9],
    7: [1, 2, 3, 4, 7, 8, 9],
    8: [1, 2, 3, 4, 6, 7, 8, 9],
  };
  return mappings[count] || [];
};

// Cells follow the selected layout; choices fill them in order (most likely first).
const shouldShowCell = (cellNumber) => {
  if (cellNumber === 5) return false; // Center cell is always shown separately
  const index = getCellPositions(choiceCount.value).indexOf(cellNumber);
  return index >= 0 && index < choices.value.length;
};

const getChoiceForCell = (cellNumber) => {
  const positions = getCellPositions(choiceCount.value);
  const index = positions.indexOf(cellNumber);
  return index >= 0 ? choices.value[index] ?? null : null;
};

const isCellHighlighted = (cellNumber: number) => dwell.gazeCell.value === cellNumber;

const getCellProgress = (cellNumber: number) => dwell.progress.value[cellNumber] ?? 0;

/** Progress shown by the gaze ring (option "ring"). */
const ringProgress = computed(() => dwell.leadingProgress());

const getCellClasses = (cellNumber: number) => {
  if (dwell.selectedCell.value === cellNumber) {
    // 3. Selected: green flash + pop
    return 'border-4 border-green-500 bg-green-100 dark:bg-green-800/60 ring-8 ring-green-400/70 animate-selection-pop';
  }
  if (isCellHighlighted(cellNumber)) {
    // 1. Gaze is on the cell
    return 'border-4 border-primary-600 dark:border-primary-400 bg-primary-50 dark:bg-primary-900/40 ring-4 ring-primary-300 dark:ring-primary-700';
  }
  return 'border-4 border-primary-400 dark:border-primary-500 bg-white dark:bg-gray-700 hover:bg-primary-50 dark:hover:bg-primary-900/20 hover:border-primary-500 dark:hover:border-primary-400';
};

/** Choice cell under the gaze, or null (outside the cells, invalid gaze, loading). */
const cellUnderGaze = (): number | null => {
  if (!isEyeTrackingConnected.value || !gazePoint.value || !gridInner.value) return null;
  if (trackingData.value && trackingData.value.valid === false) return null;
  const { x, y } = gazePoint.value;
  for (let cellNum = 1; cellNum <= 9; cellNum++) {
    if (cellNum === 5 || !shouldShowCell(cellNum)) continue;
    const el = gridInner.value.querySelector<HTMLElement>(`[data-cell="${cellNum}"]`);
    if (!el) continue;
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) continue;
    if (x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom) return cellNum;
  }
  return null;
};

// One dwell update per animation frame while the session runs (smooth fill).
let dwellFrame: number | null = null;
const dwellLoop = (now: number) => {
  if (gridLocked.value || !isActive.value) {
    dwell.reset();
  } else {
    dwell.update(cellUnderGaze(), now);
  }
  dwellFrame = requestAnimationFrame(dwellLoop);
};

/** Drop all dwell progress (new choices loading, layout change, session end). */
const stopDwelling = () => {
  dwell.reset();
};

const selectCellByClick = (cellNumber: number) => {
  const choice = getChoiceForCell(cellNumber);
  if (!choice || !isActive.value || gridLocked.value) return;
  dwell.markSelected(cellNumber);
  if (selectionSound.value) playSelectionSound();
  void selectChoice(choice, 'click');
};

watch(isEyeTrackingConnected, (connected) => {
  if (!connected) stopDwelling();
});

// New choices: start again from zero on every cell
watch(choices, () => {
  stopDwelling();
});

// Load choices from backend
const loadChoices = async () => {
  if (!isActive.value) return;

  // Cancel any previous in-flight request
  if (choicesAbortController) {
    choicesAbortController.abort();
  }
  choicesAbortController = new AbortController();
  const { signal } = choicesAbortController;

  isSearching.value = true;
  stopDwelling();
  try {
    const userIdValue = localStorage.getItem('selectedUserId');
    const caregiverIdValue = localStorage.getItem('selectedCaregiverId');
    const userId = userIdValue ? Number.parseInt(userIdValue, 10) : null;
    const caregiverId = caregiverIdValue ? Number.parseInt(caregiverIdValue, 10) : null;

    if (sessionId.value) {
      stepNumber.value += 1;
    }

    const response = await communicationAPI.getChoices({
      conversationHistory: conversationHistory.value,
      userId,
      caregiverId,
      currentText: currentText.value || null,
      sessionId: sessionId.value,
      stepNumber: sessionId.value ? stepNumber.value : null,
      aacMode: aacMode.value,
      choiceCount: choiceCount.value,
      signal,
    });

    if (signal.aborted) return;
    choices.value = response.choices || [];
    if (choices.value.length > 0) capture.choicesReady();
  } catch (err) {
    if (axios.isCancel(err) || (err instanceof DOMException && err.name === 'AbortError')) return;
    console.error('Error loading choices:', err);
    choices.value = [];
  } finally {
    if (!signal.aborted) {
      isSearching.value = false;
    }
  }
};

// Play audio from base64 data
const playAudio = async (audioBase64) => {
  if (!audioBase64) {
    console.warn('playAudio called with empty audioBase64');
    return;
  }

  console.log('playAudio called, base64 length:', audioBase64.length);

  // Store original STT state
  const wasSTTActive = isActive.value;

  // Pause STT if it's active to prevent feedback loop
  if (wasSTTActive) {
    console.log('Pausing STT during TTS playback');
    try {
      await speechToTextAPI.stop();
      // Don't update isActive.value here - we'll restore it after playback
    } catch (err) {
      console.error('Error stopping STT for TTS playback:', err);
    }
  }

  try {
    // Convert base64 to blob
    const audioData = atob(audioBase64);
    const arrayBuffer = new ArrayBuffer(audioData.length);
    const uint8Array = new Uint8Array(arrayBuffer);
    for (let i = 0; i < audioData.length; i++) {
      uint8Array[i] = audioData.charCodeAt(i);
    }

    console.log('Audio data converted, first bytes:', Array.from(uint8Array.slice(0, 10)));

    // Detect audio format - OpenRouter TTS returns MP3; WAV kept for safety
    // Check first few bytes to determine format
    let mimeType = 'audio/mpeg'; // Default to MP3 (OpenRouter TTS)
    if (uint8Array[0] === 0x52 && uint8Array[1] === 0x49 && uint8Array[2] === 0x46 && uint8Array[3] === 0x46) {
      // RIFF header indicates WAV format
      mimeType = 'audio/wav';
      console.log('Detected WAV format');
    } else if (uint8Array[0] === 0xFF && (uint8Array[1] === 0xFB || uint8Array[1] === 0xF3)) {
      // MP3 header
      mimeType = 'audio/mpeg';
      console.log('Detected MP3 format');
    } else {
      console.log('Unknown format, defaulting to MP3. First bytes:', Array.from(uint8Array.slice(0, 4)).map(b => '0x' + b.toString(16)));
    }

    // Create audio blob and play
    const blob = new Blob([arrayBuffer], { type: mimeType });
    const audioUrl = URL.createObjectURL(blob);
    console.log('Created blob URL:', audioUrl, 'size:', blob.size, 'type:', mimeType);

    const audio = new Audio(audioUrl);

    // Set volume to ensure it's audible
    audio.volume = 1.0;

    audio.addEventListener('canplaythrough', () => {
      console.log('Audio can play through');
    });

    audio.addEventListener('loadeddata', () => {
      console.log('Audio data loaded');
    });

    audio.addEventListener('loadstart', () => {
      console.log('Audio loading started');
    });

    audio.addEventListener('error', (e) => {
      console.error('Audio playback error:', e);
      console.error('Audio error details:', {
        code: audio.error?.code,
        message: audio.error?.message,
        MEDIA_ERR_ABORTED: 1,
        MEDIA_ERR_NETWORK: 2,
        MEDIA_ERR_DECODE: 3,
        MEDIA_ERR_SRC_NOT_SUPPORTED: 4
      });
      // Resume STT even if audio fails
      if (wasSTTActive) {
        resumeSTT();
      }
    });

    // Resume STT after audio finishes playing
    audio.addEventListener('ended', async () => {
      console.log('Audio playback ended');
      URL.revokeObjectURL(audioUrl);

      // Resume STT if it was active before
      if (wasSTTActive) {
        await resumeSTT();
      }
    });

    // Try to play audio
    const playPromise = audio.play();
    if (playPromise !== undefined) {
      playPromise.then(() => {
        console.log('Audio playback started successfully');
      }).catch(err => {
        console.error('Error playing audio (playPromise rejected):', err);
        // Resume STT if playback fails
        if (wasSTTActive) {
          resumeSTT();
        }
        // Try to play again after user interaction
        console.log('Attempting to play audio after user interaction...');
        document.addEventListener('click', () => {
          audio.play().catch(e => console.error('Still cannot play audio:', e));
        }, { once: true });
      });
    }
  } catch (err) {
    console.error('Error processing audio:', err);
    // Resume STT if there's an error
    if (wasSTTActive) {
      resumeSTT();
    }
  }
};

// Resume STT after TTS playback
const resumeSTT = async () => {
  console.log('Resuming STT after TTS playback');
  try {
    await speechToTextAPI.start();
    isActive.value = true;
    connectSTT();
  } catch (err) {
    console.error('Error resuming STT:', err);
    error.value = 'Failed to resume speech-to-text';
  }
};

// Select a choice
/** Change the number of cells; during a session, ask the LLM again for that many choices. */
const setChoiceCount = (count: ChoiceCount) => {
  if (count === choiceCount.value) return;
  choiceCount.value = count;
  localStorage.setItem(CHOICE_COUNT_STORAGE_KEY, String(count));
  stopDwelling();
  if (isActive.value) {
    void loadChoices();
  }
};

/** Caregiver shortcut: keys 2, 4, 6, 8 (top row or numpad) switch the grid during a session. */
const handleChoiceCountKey = (event: KeyboardEvent) => {
  if (!isActive.value || event.ctrlKey || event.altKey || event.metaKey) return;
  const target = event.target as HTMLElement | null;
  if (target && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))) {
    return;
  }
  if (event.key === 'g' || event.key === 'G') {
    // Caregiver check of the calibration: show / hide the gaze cursor for this session
    event.preventDefault();
    showGazeCursor.value = !showGazeCursor.value;
    return;
  }
  const count = Number(event.key);
  if (!isChoiceCount(count)) return;
  event.preventDefault();
  setChoiceCount(count);
};

const selectChoice = async (choice, activationMode: 'click' | 'gaze_dwell' = 'click', dwellTimeMs: number | null = null) => {
  if (!choice || !isActive.value) return;

  try {
    // Add choice text to current text
    if (choice.text) {
      const choiceText = choice.text.trim();
      const isSingleWord = choiceText.split(/\s+/).length === 1;

      if (isSingleWord) {
        if (textLines.value.length > 0) {
          const lastLine = textLines.value[textLines.value.length - 1];
          textLines.value[textLines.value.length - 1] = (lastLine + ' ' + choiceText).trim();
        } else {
          textLines.value.push(choiceText);
        }
      } else {
        textLines.value.push(choiceText);
        if (textLines.value.length > 4) {
          textLines.value = textLines.value.slice(-4);
        }
      }

      currentText.value = textLines.value.join(' ');

      conversationHistory.value.push({
        role: 'user',
        content: choice.text
      });
    }

    const response = await communicationAPI.selectChoice({
      choice_id: choice.id,
      choice_text: choice.text,
      current_text: currentText.value,
      session_id: sessionId.value,
      step_number: sessionId.value ? stepNumber.value : null,
      activation_mode: activationMode,
      dwell_time_ms: dwellTimeMs,
    });

    // Audio is played in the backend, so we don't need to play it here
    console.log('Response from select_choice:', response);

    if (!isActive.value) return;
    await loadChoices();
  } catch (err) {
    console.error('Error selecting choice:', err);
  }
};

// Only recognized words mean the caregiver speaks: `speech_started` (voice activity) also
// fires on room noise, and would keep the grid locked most of the time.
onSTTEvent('transcription_partial', (event) => capture.speechActivity(event.data.text));

onSTTEvent('transcription', (event) => {
  capture.speechEnded();
  if (!isActive.value) return;
  const transcribedText = event.data.text.trim();
  conversationHistory.value.push({
    role: 'caregiver',
    content: transcribedText,
  });
  transcriptions.value.push({
    text: transcribedText,
    timestamp: new Date(event.timestamp),
  });
  loadChoices();
});

onSTTEvent('error', (event) => {
  capture.speechEnded();
  error.value = event.data.error;
});

const loadStatus = async () => {
  try {
    const response = await speechToTextAPI.status();
    isActive.value = response.is_active;
    if (isActive.value) {
      connectSTT();
    }
  } catch (err) {
    console.error('Error loading status:', err);
  }
};

const enterFullscreen = async () => {
  try {
    const element = document.documentElement as HTMLElement & {
      webkitRequestFullscreen?: () => Promise<void>
      msRequestFullscreen?: () => Promise<void>
    };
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

const handleFullscreenChange = () => {
  const doc = document as Document & {
    webkitFullscreenElement?: Element | null
    msFullscreenElement?: Element | null
  };
  if (!doc.fullscreenElement && !doc.webkitFullscreenElement && !doc.msFullscreenElement) {
    // Exited fullscreen, reset state
    if (isFullscreen.value) {
      stopCommunication();
    }
  }
};

const startCommunication = async () => {
  unlockCalibrationAudio(); // the start click unlocks Web Audio for the selection sound
  isLoading.value = true;
  error.value = null;
  successMessage.value = null;

  try {
    // Get user and caregiver IDs from localStorage
    const userIdValue = localStorage.getItem('selectedUserId');
    const caregiverIdValue = localStorage.getItem('selectedCaregiverId');
    const userId = userIdValue ? Number.parseInt(userIdValue, 10) : null;
    const caregiverId = caregiverIdValue ? Number.parseInt(caregiverIdValue, 10) : null;

    // Create a new communication session with context
    try {
      let prompt: string | null = null;
      let llmModel: string | null = null;
      let temperature: number | null = null;
      let userNotes: string | null = null;
      try {
        const cfg = await configAPI.get() as Record<string, unknown>;
        prompt = (cfg.communicate_prompt as string) || null;
        llmModel = (cfg.model as string) || null;
        temperature = (cfg.temperature as number) ?? null;
      } catch { /* config fetch optional */ }
      if (userId) {
        try {
          const user = await usersAPI.get(userId) as Record<string, unknown>;
          userNotes = (user.notes as string) || null;
        } catch { /* user fetch optional */ }
      }
      const sessionResponse = await sessionsAPI.create({
        user_id: userId,
        caregiver_id: caregiverId,
        prompt,
        llm_model: llmModel,
        temperature,
        user_notes: userNotes,
      });
      sessionId.value = (sessionResponse as { id?: number }).id ?? null;
      stepNumber.value = 0;
      console.log('Created session:', sessionId.value);
    } catch (sessionErr) {
      console.error('Error creating session:', sessionErr);
    }

    // Start speech-to-text
    await speechToTextAPI.start();
    isActive.value = true;
    connectSTT();

    // Set fullscreen state in App.vue to hide sidebar
    isCommunicationFullscreenApp.value = true;

    // Enter fullscreen mode
    await enterFullscreen();

    // If conversation is empty, initialize with LLM choices
    if (conversationHistory.value.length === 0) {
      console.log('Conversation is empty, initializing with LLM choices');
      await loadChoices();
    }

    successMessage.value = t('communicate.started');
  } catch (err) {
    console.error('Error starting communication:', err);
    error.value = t('communicate.error');
    isActive.value = false;
    disconnectSTT();
    isCommunicationFullscreenApp.value = false;
  } finally {
    isLoading.value = false;
  }
};

const stopCommunication = async () => {
  isLoading.value = true;
  error.value = null;
  successMessage.value = null;

  // Cancel any in-flight choices request first
  if (choicesAbortController) {
    choicesAbortController.abort();
    choicesAbortController = null;
  }
  isSearching.value = false;

  try {
    // Stop dwelling if active
    stopDwelling();

    // Stop speech-to-text
    await speechToTextAPI.stop();
    isActive.value = false;
    disconnectSTT();

    // End the session if it exists
    if (sessionId.value) {
      const endedSessionId = sessionId.value;
      try {
        await sessionsAPI.update(endedSessionId, {
          ended_at: new Date().toISOString(),
        });
        console.log('Ended session:', endedSessionId);
      } catch (sessionErr) {
        console.error('Error ending session:', sessionErr);
      }
      sessionId.value = null;
      stepNumber.value = 0;

      // Reset fullscreen/sidebar before showing feedback
      isCommunicationFullscreenApp.value = false;
      exitFullscreen();

      // Reset display
      textLines.value = [];
      currentText.value = '';
      transcriptions.value = [];
      conversationHistory.value = [];
      choices.value = [];

      // Show feedback form
      pendingFeedbackSessionId.value = endedSessionId;
      showFeedbackForm.value = true;
      successMessage.value = t('communicate.stopped');
    } else {
      // No session, just reset
      textLines.value = [];
      currentText.value = '';
      transcriptions.value = [];
      conversationHistory.value = [];
      choices.value = [];
      isCommunicationFullscreenApp.value = false;
      exitFullscreen();
      successMessage.value = t('communicate.stopped');
    }
  } catch (err) {
    console.error('Error stopping communication:', err);
    error.value = t('communicate.error');
    isCommunicationFullscreenApp.value = false;
    exitFullscreen();
  } finally {
    isLoading.value = false;
  }
};

const submitFeedback = async (feedback: Record<string, unknown>) => {
  if (pendingFeedbackSessionId.value) {
    try {
      await sessionsAPI.update(pendingFeedbackSessionId.value, { feedback });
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

const toggleSpeechToText = async () => {
  if (isActive.value) {
    await stopCommunication();
  } else {
    await startCommunication();
  }

  if (successTimeout) {
    clearTimeout(successTimeout);
  }
  successTimeout = setTimeout(() => {
    successMessage.value = null;
  }, 3000);
};

// Update calibration coefficients when they change
// Update calibration coefficients in eye tracking when they change
watch(calibrationCoefficients, (newCoefficients) => {
  if (trackingCalibrationCoefficients) {
    trackingCalibrationCoefficients.value = newCoefficients;
  }
}, { immediate: true });

// Update fullscreen state in eye tracking when it changes
watch(isFullscreen, (newIsFullscreen) => {
  if (trackingIsFullscreen) {
    trackingIsFullscreen.value = newIsFullscreen;
  }
}, { immediate: true });

let positionInterval: ReturnType<typeof setInterval> | null = null;
let resizeHandler: (() => void) | null = null;

// Load display scale factor
const loadDisplayScaleFactor = async () => {
  try {
    displayScaleFactor.value = window.devicePixelRatio || 1.0;
    console.log('Display scale factor:', displayScaleFactor.value);
  } catch (err) {
    console.error('Error getting display scale factor:', err);
    displayScaleFactor.value = window.devicePixelRatio || 1.0;
  }
};

// Load configuration to get dwell_time
const loadConfig = async () => {
  try {
    const data = (await configAPI.get()) as {
      eye_tracking?: {
        dwell_time?: number
        dwell_feedback?: string
        dwell_grace_ms?: number
        dwell_start_delay_ms?: number
        selection_cooldown_ms?: number
        selection_sound?: boolean
        capture_sound?: boolean
        show_gaze_cursor?: boolean
      }
    };
    const et = data.eye_tracking ?? {};
    if (et.dwell_time) dwellTime.value = et.dwell_time;
    if (et.dwell_feedback === 'fill_bottom' || et.dwell_feedback === 'fill_center' || et.dwell_feedback === 'ring') {
      dwellFeedback.value = et.dwell_feedback;
    }
    if (typeof et.dwell_grace_ms === 'number') dwellGraceMs.value = et.dwell_grace_ms;
    if (typeof et.dwell_start_delay_ms === 'number') dwellStartDelayMs.value = et.dwell_start_delay_ms;
    if (typeof et.selection_cooldown_ms === 'number') selectionCooldownMs.value = et.selection_cooldown_ms;
    if (typeof et.selection_sound === 'boolean') selectionSound.value = et.selection_sound;
    if (typeof et.capture_sound === 'boolean') captureSound.value = et.capture_sound;
    if (typeof et.show_gaze_cursor === 'boolean') showGazeCursor.value = et.show_gaze_cursor;
  } catch (err) {
    console.error('Error loading config:', err);
    // Use default dwell_time
  }
};

// Update grid size on window resize
const updateGridSize = () => {
  // Force reactivity update
  if (gridStyle.value) {
    // Trigger computed property recalculation
  }
};

onMounted(() => {
  loadStatus();
  // Don't load choices on mount - wait for first transcription
  loadDisplayScaleFactor();
  loadConfig();

  // Initialize eye tracking offsets (important for correct gaze coordinates)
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
  if (resizeHandler) {
    window.addEventListener('resize', resizeHandler);
  }

  // Gaze dwell: checked on every animation frame
  dwellFrame = requestAnimationFrame(dwellLoop);

  // Listen for window resize to update grid
  window.addEventListener('resize', updateGridSize);

  // Keys 2 / 4 / 6 / 8 change the number of choice cells during a session
  window.addEventListener('keydown', handleChoiceCountKey);

  // Listen for fullscreen changes
  const handleFullscreenChange = () => {
    const doc = document as Document & {
      webkitFullscreenElement?: Element | null
      msFullscreenElement?: Element | null
    };
    if (!doc.fullscreenElement && !doc.webkitFullscreenElement && !doc.msFullscreenElement) {
      if (isFullscreen.value) {
        stopCommunication();
      }
    } else {
      // Fullscreen entered, update grid size
      setTimeout(() => {
        updateGridSize();
      }, 100);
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
  // Cancel any in-flight choices request
  if (choicesAbortController) {
    choicesAbortController.abort();
    choicesAbortController = null;
  }

  // Stop dwelling
  stopDwelling();

  // Clean up position tracking
  if (positionInterval) {
    clearInterval(positionInterval);
  }
  if (resizeHandler) {
    window.removeEventListener('resize', resizeHandler);
  }

  // Remove window resize listener
  window.removeEventListener('resize', updateGridSize);
  window.removeEventListener('keydown', handleChoiceCountKey);

  // Remove fullscreen event listeners
  if (fullscreenChangeHandlers && fullscreenChangeHandlers.length > 0) {
    fullscreenChangeHandlers.forEach(({ event, handler }) => {
      document.removeEventListener(event, handler);
    });
  }

  // Exit fullscreen if still active when component unmounts
  if (isFullscreen.value) {
    exitFullscreen();
    isCommunicationFullscreenApp.value = false;
  }

  disconnectSTT();
  if (successTimeout) {
    clearTimeout(successTimeout);
  }
  if (dwellFrame !== null) {
    cancelAnimationFrame(dwellFrame);
    dwellFrame = null;
  }
  dwell.dispose();
});
</script>

