<template>
  <div class="min-h-screen bg-gray-50 dark:bg-gray-900 p-6">
    <div class="max-w-7xl mx-auto">
      <!-- Header -->
      <div class="flex items-center justify-between mb-6">
        <h1 class="text-3xl font-bold text-gray-900 dark:text-white">
          {{ $t('setup.title') }}
        </h1>
        <div v-if="!isEditMode" class="flex items-center gap-3">
          <!-- Copy the settings to another machine -->
          <button
            type="button"
            :disabled="loading || transferring"
            class="px-4 py-2 rounded-lg transition-colors flex items-center space-x-2 border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
            :title="$t('setup.transfer.exportHelp')"
            @click="exportSettings"
          >
            <ArrowDownTrayIcon class="w-5 h-5" aria-hidden="true" />
            <span>{{ $t('setup.transfer.export') }}</span>
          </button>
          <button
            type="button"
            :disabled="loading || transferring"
            class="px-4 py-2 rounded-lg transition-colors flex items-center space-x-2 border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
            :title="$t('setup.transfer.importHelp')"
            @click="importInput?.click()"
          >
            <ArrowUpTrayIcon class="w-5 h-5" aria-hidden="true" />
            <span>{{ $t('setup.transfer.import') }}</span>
          </button>
          <input
            ref="importInput"
            type="file"
            accept="application/json,.json"
            class="hidden"
            :aria-label="$t('setup.transfer.import')"
            @change="onImportFile"
          />
          <button
            @click="enterEditMode"
            class="px-4 py-2 bg-primary-600 hover:bg-primary-700 text-white rounded-lg transition-colors flex items-center space-x-2"
          >
            <PencilIcon class="w-5 h-5" />
            <span>{{ $t('setup.edit') }}</span>
          </button>
        </div>
      </div>

      <!-- Export / import result (kept apart from the form error, which hides the form) -->
      <div
        v-if="transferMessage"
        role="status"
        aria-live="polite"
        :class="[
          'rounded-lg p-4 mb-6 border',
          transferMessage.kind === 'error'
            ? 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800 text-red-800 dark:text-red-200'
            : 'bg-green-50 dark:bg-green-900/20 border-green-200 dark:border-green-800 text-green-800 dark:text-green-200',
        ]"
      >
        {{ transferMessage.text }}
      </div>

      <!-- Loading State -->
      <div v-if="loading" class="flex justify-center items-center py-12">
        <div class="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>

      <!-- Error State -->
      <div v-else-if="error" class="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4 mb-6">
        <p class="text-red-800 dark:text-red-200">{{ error }}</p>
      </div>

      <!-- Success Message -->
      <div
        v-if="successMessage"
        class="bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg p-4 mb-6"
      >
        <p class="text-green-800 dark:text-green-200">{{ successMessage }}</p>
      </div>

      <!-- Configuration Form -->
      <form v-else @submit.prevent="saveConfig" class="bg-white dark:bg-gray-800 rounded-lg shadow-md p-6">
        <TabGroup>
          <TabList class="flex items-center gap-2 border-b border-gray-200 dark:border-gray-700">
            <Tab v-slot="{ selected }">
              <button
                type="button"
                :class="[
                  'px-4 py-2 text-sm font-semibold transition-colors border-b-2',
                  selected
                    ? 'border-primary-600 text-primary-600 dark:text-primary-400'
                    : 'border-transparent text-gray-600 dark:text-gray-300 hover:text-gray-900 dark:hover:text-white',
                ]"
              >
                {{ $t('setup.aiSettings.title') }}
              </button>
            </Tab>
            <Tab v-slot="{ selected }">
              <button
                type="button"
                :class="[
                  'px-4 py-2 text-sm font-semibold transition-colors border-b-2',
                  selected
                    ? 'border-primary-600 text-primary-600 dark:text-primary-400'
                    : 'border-transparent text-gray-600 dark:text-gray-300 hover:text-gray-900 dark:hover:text-white',
                ]"
              >
                {{ $t('setup.eyeTracking.title') }}
              </button>
            </Tab>
            <Tab v-slot="{ selected }">
              <button
                type="button"
                :class="[
                  'px-4 py-2 text-sm font-semibold transition-colors border-b-2',
                  selected
                    ? 'border-primary-600 text-primary-600 dark:text-primary-400'
                    : 'border-transparent text-gray-600 dark:text-gray-300 hover:text-gray-900 dark:hover:text-white',
                ]"
              >
                {{ $t('setup.calibration.title') }}
              </button>
            </Tab>
            <Tab v-slot="{ selected }">
              <button
                type="button"
                :class="[
                  'px-4 py-2 text-sm font-semibold transition-colors border-b-2',
                  selected
                    ? 'border-primary-600 text-primary-600 dark:text-primary-400'
                    : 'border-transparent text-gray-600 dark:text-gray-300 hover:text-gray-900 dark:hover:text-white',
                ]"
              >
                {{ $t('setup.tts.title') }}
              </button>
            </Tab>
            <Tab v-slot="{ selected }">
              <button
                type="button"
                :class="[
                  'px-4 py-2 text-sm font-semibold transition-colors border-b-2',
                  selected
                    ? 'border-primary-600 text-primary-600 dark:text-primary-400'
                    : 'border-transparent text-gray-600 dark:text-gray-300 hover:text-gray-900 dark:hover:text-white',
                ]"
              >
                {{ $t('setup.keyboards.title') }}
              </button>
            </Tab>
          </TabList>

          <TabPanels class="pt-6 space-y-6">
            <TabPanel>
              <!-- AI Settings Section -->
              <div class="space-y-6">
                <h2 class="text-xl font-semibold text-gray-900 dark:text-white">
                  {{ $t('setup.aiSettings.title') }}
                </h2>

          <!-- AI Provider -->
          <div>
          <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            {{ $t('setup.provider') }}
          </label>
          <select
            v-model="config.provider"
            :disabled="!isEditMode"
            class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
          >
            <option value="openai">OpenAI</option>
            <option value="anthropic">Anthropic</option>
            <option value="openrouter">OpenRouter</option>
          </select>
          <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
            {{ $t('setup.providerDescription') }}
          </p>
        </div>

        <!-- Model -->
        <div>
          <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            {{ $t('setup.model') }}
          </label>
          <input
            v-model="config.model"
            type="text"
            :disabled="!isEditMode"
            class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
            :placeholder="config.provider === 'openrouter' ? $t('setup.modelPlaceholderOpenRouter') : $t('setup.modelPlaceholder')"
          />
          <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
            {{ config.provider === 'openrouter' ? $t('setup.modelDescriptionOpenRouter') : $t('setup.modelDescription') }}
          </p>
        </div>

        <!-- Temperature -->
        <div>
          <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            {{ $t('setup.temperature') }}: {{ config.temperature.toFixed(1) }}
          </label>
          <input
            v-model.number="config.temperature"
            type="range"
            min="0"
            max="2"
            step="0.1"
            :disabled="!isEditMode"
            class="w-full h-2 bg-gray-200 dark:bg-gray-700 rounded-lg appearance-none disabled:cursor-not-allowed"
            :class="isEditMode ? 'cursor-pointer' : 'cursor-not-allowed opacity-50'"
          />
          <div class="flex justify-between text-xs text-gray-500 dark:text-gray-400 mt-1">
            <span>0.0</span>
            <span>1.0</span>
            <span>2.0</span>
          </div>
          <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
            {{ $t('setup.temperatureDescription') }}
          </p>
        </div>

        <!-- Communicate Prompt -->
        <div>
          <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            {{ $t('setup.communicatePrompt') }}
          </label>
          <textarea
            v-model="config.communicate_prompt"
            rows="6"
            :disabled="!isEditMode"
            class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 font-mono text-sm disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
            :placeholder="$t('setup.communicatePromptPlaceholder')"
          />
          <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
            {{ $t('setup.communicatePromptDescription') }}
          </p>
        </div>

        <!-- Keyboard Prompt -->
        <div>
          <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            {{ $t('setup.keyboardPrompt') }}
          </label>
          <textarea
            v-model="config.keyboard_prompt"
            rows="4"
            :disabled="!isEditMode"
            class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 font-mono text-sm disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
            :placeholder="$t('setup.keyboardPromptPlaceholder')"
          />
          <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
            {{ $t('setup.keyboardPromptDescription') }}
          </p>
        </div>

        <!-- Session analysis prompt -->
        <div>
          <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            {{ $t('setup.sessionAnalysisPrompt') }}
          </label>
          <textarea
            v-model="config.prompt_session_analysis"
            rows="6"
            :disabled="!isEditMode"
            class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 font-mono text-sm disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
            :placeholder="$t('setup.sessionAnalysisPromptPlaceholder')"
          />
          <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
            {{ $t('setup.sessionAnalysisPromptDescription') }}
          </p>
        </div>
              </div>
            </TabPanel>

            <TabPanel>
              <!-- Eye Tracking Configuration Section -->
              <div class="space-y-6">
                <h2 class="text-xl font-semibold text-gray-900 dark:text-white">
                  {{ $t('setup.eyeTracking.title') }}
                </h2>

          <!-- Eye Used -->
          <div class="mb-4">
            <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.eyeTracking.eyeUsed') }}
            </label>
            <select
              v-model="config.eye_tracking.eye_used"
              :disabled="!isEditMode"
              class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
            >
              <option value="left">{{ $t('setup.eyeTracking.eyeLeft') }}</option>
              <option value="right">{{ $t('setup.eyeTracking.eyeRight') }}</option>
              <option value="both">{{ $t('setup.eyeTracking.eyeBoth') }}</option>
            </select>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.eyeTracking.eyeUsedDescription') }}
            </p>
          </div>

          <!-- Dwell Time -->
          <div class="mb-4">
            <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.eyeTracking.dwellTime') }}: {{ config.eye_tracking.dwell_time.toFixed(1) }} {{ $t('setup.eyeTracking.seconds') }}
            </label>
            <input
              v-model.number="config.eye_tracking.dwell_time"
              type="range"
              min="0.5"
              max="10.0"
              step="0.1"
              :disabled="!isEditMode"
              class="w-full h-2 bg-gray-200 dark:bg-gray-700 rounded-lg appearance-none disabled:cursor-not-allowed"
              :class="isEditMode ? 'cursor-pointer' : 'cursor-not-allowed opacity-50'"
            />
            <div class="flex justify-between text-xs text-gray-500 dark:text-gray-400 mt-1">
              <span>0.5s</span>
              <span>2.0s</span>
              <span>10.0s</span>
            </div>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.eyeTracking.dwellTimeDescription') }}
            </p>
          </div>

          <h3 class="pt-2 text-lg font-semibold text-gray-900 dark:text-white">
            {{ $t('setup.eyeTracking.gridTitle') }}
          </h3>

          <!-- Dwell progress feedback -->
          <div class="mb-4">
            <label for="dwell-feedback" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.eyeTracking.dwellFeedback') }}
            </label>
            <select
              id="dwell-feedback"
              v-model="config.eye_tracking.dwell_feedback"
              :disabled="!isEditMode"
              class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
            >
              <option value="fill_bottom">{{ $t('setup.eyeTracking.dwellFeedbackFillBottom') }}</option>
              <option value="fill_center">{{ $t('setup.eyeTracking.dwellFeedbackFillCenter') }}</option>
              <option value="ring">{{ $t('setup.eyeTracking.dwellFeedbackRing') }}</option>
            </select>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.eyeTracking.dwellFeedbackDescription') }}
            </p>
          </div>

          <!-- Start delay before filling -->
          <div class="mb-4">
            <label for="dwell-start-delay" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.eyeTracking.dwellStartDelay') }}: {{ config.eye_tracking.dwell_start_delay_ms }} ms
            </label>
            <input
              id="dwell-start-delay"
              v-model.number="config.eye_tracking.dwell_start_delay_ms"
              type="range"
              min="0"
              max="2000"
              step="50"
              :disabled="!isEditMode"
              class="w-full h-2 bg-gray-200 dark:bg-gray-700 rounded-lg appearance-none disabled:cursor-not-allowed"
              :class="isEditMode ? 'cursor-pointer' : 'cursor-not-allowed opacity-50'"
            />
            <div class="flex justify-between text-xs text-gray-500 dark:text-gray-400 mt-1">
              <span>0 ms</span>
              <span>300 ms</span>
              <span>2000 ms</span>
            </div>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.eyeTracking.dwellStartDelayDescription') }}
            </p>
          </div>

          <!-- Grace period -->
          <div class="mb-4">
            <label for="dwell-grace" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.eyeTracking.dwellGrace') }}: {{ config.eye_tracking.dwell_grace_ms }} ms
            </label>
            <input
              id="dwell-grace"
              v-model.number="config.eye_tracking.dwell_grace_ms"
              type="range"
              min="0"
              max="1000"
              step="50"
              :disabled="!isEditMode"
              class="w-full h-2 bg-gray-200 dark:bg-gray-700 rounded-lg appearance-none disabled:cursor-not-allowed"
              :class="isEditMode ? 'cursor-pointer' : 'cursor-not-allowed opacity-50'"
            />
            <div class="flex justify-between text-xs text-gray-500 dark:text-gray-400 mt-1">
              <span>0 ms</span>
              <span>250 ms</span>
              <span>1000 ms</span>
            </div>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.eyeTracking.dwellGraceDescription') }}
            </p>
          </div>

          <!-- Cooldown after a selection -->
          <div class="mb-4">
            <label for="selection-cooldown" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.eyeTracking.selectionCooldown') }}: {{ config.eye_tracking.selection_cooldown_ms }} ms
            </label>
            <input
              id="selection-cooldown"
              v-model.number="config.eye_tracking.selection_cooldown_ms"
              type="range"
              min="0"
              max="3000"
              step="50"
              :disabled="!isEditMode"
              class="w-full h-2 bg-gray-200 dark:bg-gray-700 rounded-lg appearance-none disabled:cursor-not-allowed"
              :class="isEditMode ? 'cursor-pointer' : 'cursor-not-allowed opacity-50'"
            />
            <div class="flex justify-between text-xs text-gray-500 dark:text-gray-400 mt-1">
              <span>0 ms</span>
              <span>750 ms</span>
              <span>3000 ms</span>
            </div>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.eyeTracking.selectionCooldownDescription') }}
            </p>
          </div>

          <!-- Sound and cursor -->
          <div class="mb-4 space-y-3">
            <label class="flex items-start gap-3">
              <input
                v-model="config.eye_tracking.selection_sound"
                type="checkbox"
                :disabled="!isEditMode"
                class="mt-1 w-5 h-5 rounded border-gray-300 text-primary-600 focus:ring-primary-500"
              />
              <span>
                <span class="block text-sm font-medium text-gray-700 dark:text-gray-300">{{ $t('setup.eyeTracking.selectionSound') }}</span>
                <span class="block text-sm text-gray-500 dark:text-gray-400">{{ $t('setup.eyeTracking.selectionSoundDescription') }}</span>
              </span>
            </label>
            <label class="flex items-start gap-3">
              <input
                v-model="config.eye_tracking.capture_sound"
                type="checkbox"
                :disabled="!isEditMode"
                class="mt-1 w-5 h-5 rounded border-gray-300 text-primary-600 focus:ring-primary-500"
              />
              <span>
                <span class="block text-sm font-medium text-gray-700 dark:text-gray-300">{{ $t('setup.eyeTracking.captureSound') }}</span>
                <span class="block text-sm text-gray-500 dark:text-gray-400">{{ $t('setup.eyeTracking.captureSoundDescription') }}</span>
              </span>
            </label>
            <label class="flex items-start gap-3">
              <input
                v-model="config.eye_tracking.show_gaze_cursor"
                type="checkbox"
                :disabled="!isEditMode"
                class="mt-1 w-5 h-5 rounded border-gray-300 text-primary-600 focus:ring-primary-500"
              />
              <span>
                <span class="block text-sm font-medium text-gray-700 dark:text-gray-300">{{ $t('setup.eyeTracking.showGazeCursor') }}</span>
                <span class="block text-sm text-gray-500 dark:text-gray-400">{{ $t('setup.eyeTracking.showGazeCursorDescription') }}</span>
              </span>
            </label>
          </div>
              </div>
            </TabPanel>

            <TabPanel>
              <!-- Calibration Settings Section -->
              <div class="space-y-6">
                <div class="flex items-center justify-between gap-4">
                  <h2 class="text-xl font-semibold text-gray-900 dark:text-white">
                    {{ $t('setup.calibration.title') }}
                  </h2>
                  <button
                    v-if="isEditMode"
                    type="button"
                    @click="resetCalibrationSettings"
                    class="px-3 py-1.5 text-sm bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 text-gray-700 dark:text-gray-300 rounded-lg transition-colors"
                  >
                    {{ $t('setup.calibration.resetDefaults') }}
                  </button>
                </div>
                <p class="text-sm text-gray-500 dark:text-gray-400">
                  {{ $t('setup.calibration.intro') }}
                </p>

                <div class="grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-5">
                  <div v-for="field in CALIBRATION_FIELDS" :key="field.key">
                    <label
                      :for="`cal-${field.key}`"
                      class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2"
                    >
                      {{ $t(`setup.calibration.fields.${field.key}.label`) }}
                    </label>
                    <div class="flex items-center gap-2">
                      <input
                        :id="`cal-${field.key}`"
                        v-model.number="config.calibration[field.key]"
                        type="number"
                        :min="field.min"
                        :max="field.max"
                        :step="field.step"
                        :disabled="!isEditMode"
                        class="w-32 px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
                      />
                      <span class="text-sm text-gray-600 dark:text-gray-400">
                        {{ $t(`setup.calibration.units.${field.unit}`) }}
                      </span>
                    </div>
                    <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
                      {{ $t(`setup.calibration.fields.${field.key}.description`) }}
                      <span class="whitespace-nowrap">({{ field.min }}–{{ field.max }} · {{ $t('setup.calibration.default') }} {{ DEFAULT_CALIBRATION_SETTINGS[field.key] }})</span>
                    </p>
                  </div>

                  <div v-for="key in CALIBRATION_BOOLEAN_FIELDS" :key="key">
                    <label class="flex items-start gap-3 cursor-pointer">
                      <input
                        v-model="config.calibration[key]"
                        type="checkbox"
                        :disabled="!isEditMode"
                        class="mt-1 h-4 w-4 rounded border-gray-300 text-primary-600 focus:ring-primary-500 disabled:cursor-not-allowed"
                      />
                      <span>
                        <span class="block text-sm font-medium text-gray-700 dark:text-gray-300">
                          {{ $t(`setup.calibration.fields.${key}.label`) }}
                        </span>
                        <span class="block mt-1 text-sm text-gray-500 dark:text-gray-400">
                          {{ $t(`setup.calibration.fields.${key}.description`) }}
                        </span>
                      </span>
                    </label>
                  </div>
                </div>
              </div>
            </TabPanel>

            <TabPanel>
              <!-- TTS Configuration Section -->
              <div class="space-y-6">
                <h2 class="text-xl font-semibold text-gray-900 dark:text-white">
                  {{ $t('setup.tts.title') }}
                </h2>

          <!-- TTS Language -->
          <div class="mb-4">
            <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.tts.language') }}
            </label>
            <select
              v-model="config.tts_language"
              :disabled="!isEditMode"
              class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
            >
              <option value="fr">Français (fr-FR)</option>
              <option value="en">English (en-US)</option>
              <option value="es">Español (es-ES)</option>
              <option value="de">Deutsch (de-DE)</option>
              <option value="it">Italiano (it-IT)</option>
            </select>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.tts.languageDescription') }}
            </p>
          </div>

          <!-- TTS Model (OpenRouter) -->
          <div class="mb-4">
            <label for="tts-model" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.tts.model') }}
            </label>
            <select
              id="tts-model"
              v-model="config.tts_model"
              :disabled="!isEditMode"
              class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
              @change="onTtsModelChange"
            >
              <option
                v-for="m in ttsModelOptions"
                :key="m.id"
                :value="m.id"
              >
                {{ m.name }} ({{ m.id }})
              </option>
            </select>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.tts.modelDescription') }}
            </p>
            <p v-if="ttsModelsLoading" class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.tts.modelsLoading') }}
            </p>
            <p v-else-if="ttsModelsError" class="mt-1 text-sm text-amber-700 dark:text-amber-400">
              {{ $t('setup.tts.modelsError') }}
            </p>
          </div>

          <!-- TTS Voice -->
          <div class="mb-4">
            <label for="tts-voice" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.tts.voiceName') }}
            </label>
            <select
              v-if="ttsVoiceOptions.length"
              id="tts-voice"
              v-model="config.tts_voice_name"
              :disabled="!isEditMode"
              class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
            >
              <option v-for="v in ttsVoiceOptions" :key="v" :value="v">{{ v }}</option>
            </select>
            <input
              v-else
              id="tts-voice"
              v-model="config.tts_voice_name"
              type="text"
              :disabled="!isEditMode"
              class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
              :placeholder="$t('setup.tts.voiceNamePlaceholder')"
            />
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.tts.voiceNameDescription') }}
            </p>
          </div>

          <!-- OpenRouter provider routing (optional) -->
          <div class="mb-4">
            <label for="tts-provider" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.tts.provider') }}
            </label>
            <input
              id="tts-provider"
              v-model="config.tts_provider"
              type="text"
              :disabled="!isEditMode"
              class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
              :placeholder="$t('setup.tts.providerPlaceholder')"
            />
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.tts.providerDescription') }}
            </p>
          </div>

          <!-- TTS Speaking Rate -->
          <div class="mb-4">
            <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.tts.speakingRate') }}: {{ config.tts_speaking_rate.toFixed(2) }}x
            </label>
            <input
              v-model.number="config.tts_speaking_rate"
              type="range"
              min="0.25"
              max="4.0"
              step="0.05"
              :disabled="!isEditMode"
              class="w-full h-2 bg-gray-200 dark:bg-gray-700 rounded-lg appearance-none disabled:cursor-not-allowed"
              :class="isEditMode ? 'cursor-pointer' : 'cursor-not-allowed opacity-50'"
            />
            <div class="flex justify-between text-xs text-gray-500 dark:text-gray-400 mt-1">
              <span>0.25x</span>
              <span>1.0x</span>
              <span>4.0x</span>
            </div>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.tts.speakingRateDescription') }}
            </p>
          </div>

          <!-- Voice test -->
          <div class="mb-4">
            <label for="tts-test-text" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('setup.tts.testText') }}
            </label>
            <div class="flex gap-2">
              <input
                id="tts-test-text"
                v-model="ttsTestText"
                type="text"
                maxlength="500"
                class="flex-1 px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
              <button
                type="button"
                :disabled="ttsTesting || !ttsTestText.trim()"
                class="px-4 py-2 bg-primary-600 hover:bg-primary-700 text-white rounded-lg transition-colors disabled:opacity-50 font-medium"
                @click="testTtsVoice"
              >
                {{ ttsTesting ? $t('setup.tts.testing') : $t('setup.tts.test') }}
              </button>
            </div>
            <p
              v-if="ttsTestError"
              class="mt-1 text-sm text-red-600 dark:text-red-400"
              role="alert"
            >
              {{ ttsTestError }}
            </p>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
              {{ $t('setup.tts.testDescription') }}
            </p>
          </div>
              </div>
            </TabPanel>
            <TabPanel>
              <div class="space-y-6">
                <div class="flex items-center justify-between">
                  <h2 class="text-xl font-semibold text-gray-900 dark:text-white">
                    {{ $t('setup.keyboards.title') }}
                  </h2>
                  <button
                    type="button"
                    :disabled="!isEditMode"
                    @click="resetKeyboardForm"
                    class="px-3 py-2 text-sm font-semibold rounded-lg border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {{ $t('setup.keyboards.new') }}
                  </button>
                </div>

                <div v-if="keyboardError" class="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4">
                  <p class="text-red-800 dark:text-red-200">{{ keyboardError }}</p>
                </div>
                <div v-if="keyboardSuccess" class="bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg p-4">
                  <p class="text-green-800 dark:text-green-200">{{ keyboardSuccess }}</p>
                </div>

                <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  <div class="border border-gray-200 dark:border-gray-700 rounded-lg p-4">
                    <h3 class="text-sm font-semibold text-gray-700 dark:text-gray-200 mb-3">
                      {{ $t('setup.keyboards.list') }}
                    </h3>
                    <div v-if="keyboardLoading" class="text-sm text-gray-500 dark:text-gray-400">
                      {{ $t('setup.keyboards.loading') }}
                    </div>
                    <div v-else class="space-y-2">
                      <div
                        v-for="(layout, layoutIndex) in sortedKeyboardLayouts"
                        :key="layout.id"
                        class="flex items-stretch gap-2 rounded-lg border border-gray-200 dark:border-gray-700"
                        :class="selectedKeyboardId === layout.id ? 'bg-primary-50 dark:bg-primary-900/30 border-primary-500' : 'bg-white dark:bg-gray-800'"
                      >
                        <div class="flex flex-col justify-center gap-0.5 py-1 pl-1 shrink-0 border-r border-gray-200 dark:border-gray-600">
                          <button
                            type="button"
                            :disabled="!isEditMode || layoutIndex === 0 || keyboardSaving"
                            :title="$t('setup.keyboards.moveUp')"
                            @click="moveKeyboardLayout(layout, 'up')"
                            class="p-2 rounded-md border border-transparent hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-700 dark:text-gray-200 disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:bg-transparent"
                          >
                            <ArrowUpIcon class="w-5 h-5" />
                          </button>
                          <button
                            type="button"
                            :disabled="!isEditMode || layoutIndex >= sortedKeyboardLayouts.length - 1 || keyboardSaving"
                            :title="$t('setup.keyboards.moveDown')"
                            @click="moveKeyboardLayout(layout, 'down')"
                            class="p-2 rounded-md border border-transparent hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-700 dark:text-gray-200 disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:bg-transparent"
                          >
                            <ArrowDownIcon class="w-5 h-5" />
                          </button>
                        </div>
                        <div
                          role="button"
                          tabindex="0"
                          class="flex-1 min-w-0 text-left px-3 py-2 hover:bg-gray-50/80 dark:hover:bg-gray-700/50 rounded-r-lg cursor-pointer"
                          @click="selectKeyboardLayout(layout)"
                          @keydown.enter.prevent="selectKeyboardLayout(layout)"
                          @keydown.space.prevent="selectKeyboardLayout(layout)"
                        >
                          <div class="flex items-center justify-between gap-2">
                            <div class="min-w-0">
                              <p class="text-sm font-semibold text-gray-900 dark:text-white">{{ layout.name }}</p>
                              <p v-if="layout.description" class="text-xs text-gray-500 dark:text-gray-400 truncate">{{ layout.description }}</p>
                            </div>
                            <button
                              type="button"
                              :disabled="!isEditMode"
                              @click.stop="deleteKeyboardLayout(layout.id)"
                              class="shrink-0 text-xs text-red-600 hover:text-red-700 disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                              {{ $t('setup.keyboards.delete') }}
                            </button>
                          </div>
                        </div>
                      </div>
                      <p v-if="keyboardLayouts.length === 0" class="text-sm text-gray-500 dark:text-gray-400">
                        {{ $t('setup.keyboards.empty') }}
                      </p>
                    </div>
                  </div>

                  <div class="border border-gray-200 dark:border-gray-700 rounded-lg p-4 space-y-4">
                    <h3 class="text-sm font-semibold text-gray-700 dark:text-gray-200">
                      {{ selectedKeyboardId ? $t('setup.keyboards.edit') : $t('setup.keyboards.create') }}
                    </h3>
                    <div>
                      <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        {{ $t('setup.keyboards.name') }}
                      </label>
                      <input
                        v-model="keyboardForm.name"
                        type="text"
                        :disabled="!isEditMode"
                        class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
                      />
                    </div>
                    <div>
                      <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        {{ $t('setup.keyboards.sortOrder') }}
                      </label>
                      <input
                        v-model.number="keyboardForm.sort_order"
                        type="number"
                        min="0"
                        step="1"
                        :disabled="!isEditMode || !selectedKeyboardId"
                        class="w-full max-w-xs px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
                      />
                      <p class="text-xs text-gray-500 dark:text-gray-400 mt-1">
                        {{ selectedKeyboardId ? $t('setup.keyboards.sortOrderHelp') : $t('setup.keyboards.sortOrderNewHelp') }}
                      </p>
                    </div>
                    <div>
                      <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        {{ $t('setup.keyboards.description') }}
                      </label>
                      <textarea
                        v-model="keyboardForm.description"
                        rows="2"
                        :disabled="!isEditMode"
                        class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
                      />
                    </div>
                    <div class="grid grid-cols-3 gap-3">
                      <div>
                        <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                          {{ $t('setup.keyboards.rows') }}
                        </label>
                        <input
                          v-model.number="keyboardForm.rows"
                          type="number"
                          min="1"
                          :disabled="!isEditMode"
                          class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
                        />
                      </div>
                      <div>
                        <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                          {{ $t('setup.keyboards.columns') }}
                        </label>
                        <input
                          v-model.number="keyboardForm.columns"
                          type="number"
                          min="1"
                          :disabled="!isEditMode"
                          class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
                        />
                      </div>
                      <div>
                        <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                          {{ $t('setup.keyboards.predictive') }}
                        </label>
                        <input
                          v-model.number="keyboardForm.predictive_cells"
                          type="number"
                          min="0"
                          :disabled="!isEditMode"
                          class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
                        />
                      </div>
                    </div>
                    <div>
                      <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        {{ $t('setup.keyboards.cells') }}
                      </label>
                      <div class="space-y-2">
                        <div
                          v-for="(row, rowIndex) in cellsMatrix"
                          :key="`row-${rowIndex}`"
                          class="grid gap-2"
                          :style="{ gridTemplateColumns: `repeat(${keyboardForm.columns}, minmax(0, 1fr))` }"
                        >
                          <input
                            v-for="(cell, colIndex) in row"
                            :key="`cell-${rowIndex}-${colIndex}`"
                            v-model="cellsMatrix[rowIndex][colIndex]"
                            type="text"
                            :disabled="!isEditMode"
                            class="w-full px-2 py-1 text-xs border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed"
                          />
                        </div>
                      </div>
                      <p class="text-xs text-gray-500 dark:text-gray-400 mt-1">
                        {{ $t('setup.keyboards.cellsHelp') }}
                      </p>
                    </div>
                    <div class="flex items-center gap-3">
                      <button
                        type="button"
                        :disabled="!isEditMode || keyboardSaving"
                        @click="saveKeyboardLayout"
                        class="px-4 py-2 bg-primary-600 hover:bg-primary-700 text-white rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                      >
                        {{ selectedKeyboardId ? $t('setup.keyboards.update') : $t('setup.keyboards.create') }}
                      </button>
                      <button
                        v-if="selectedKeyboardId"
                        type="button"
                        :disabled="!isEditMode"
                        @click="resetKeyboardForm"
                        class="px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
                      >
                        {{ $t('setup.keyboards.cancel') }}
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </TabPanel>
          </TabPanels>
        </TabGroup>

        <!-- Action Buttons (only shown in edit mode) -->
        <div v-if="isEditMode" class="flex space-x-3 pt-6 border-t border-gray-200 dark:border-gray-700">
          <button
            type="button"
            @click="cancelEdit"
            class="flex-1 px-6 py-2 bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 text-gray-700 dark:text-gray-300 rounded-lg transition-colors font-medium"
          >
            {{ $t('setup.cancel') }}
          </button>
          <button
            type="submit"
            :disabled="saving"
            class="flex-1 px-6 py-2 bg-primary-600 hover:bg-primary-700 text-white rounded-lg transition-colors disabled:opacity-50 font-medium"
          >
            {{ saving ? $t('setup.saving') : $t('setup.save') }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Tab, TabGroup, TabList, TabPanel, TabPanels } from '@headlessui/vue';
import {
  ArrowDownIcon,
  ArrowDownTrayIcon,
  ArrowUpIcon,
  ArrowUpTrayIcon,
  PencilIcon,
} from '@heroicons/vue/24/outline';
import { configAPI, keyboardLayoutsAPI, ttsAPI } from '../services/api';
import type { KeyboardLayoutRead, TTSModel } from '../types/api';
import {
  CALIBRATION_BOOLEAN_FIELDS,
  CALIBRATION_FIELDS,
  DEFAULT_CALIBRATION_SETTINGS,
  findInvalidCalibrationField,
  normalizeCalibrationSettings,
  type CalibrationSettings,
} from '../utils/calibrationSettings';

const { t } = useI18n();

interface AppConfig {
  provider: string
  model: string
  temperature: number
  communicate_prompt: string
  keyboard_prompt: string
  prompt_session_analysis: string
  tts_language: string
  tts_model: string
  tts_provider: string
  tts_voice_name: string
  tts_speaking_rate: number
  eye_tracking: EyeTrackingSettings
  calibration: CalibrationSettings
  /** Fields not edited on this page (kept so saving does not reset them) */
  [key: string]: unknown
}

const DEFAULT_TTS_MODEL = 'mistralai/voxtral-mini-tts-3-0';
const DEFAULT_TTS_VOICE = 'fr_marie_happy';

const ttsModels = ref<TTSModel[]>([]);
const ttsModelsLoading = ref(false);
const ttsModelsError = ref(false);
const ttsTestText = ref(t('setup.tts.testSample'));
const ttsTesting = ref(false);
const ttsTestError = ref<string | null>(null);

/** Models listed by OpenRouter, plus the configured one if the list is unavailable. */
const ttsModelOptions = computed<TTSModel[]>(() => {
  const current = config.value.tts_model;
  if (!current || ttsModels.value.some((m) => m.id === current)) return ttsModels.value;
  return [{ id: current, name: current, voices: [] }, ...ttsModels.value];
});

const ttsVoiceOptions = computed<string[]>(() => {
  const voices = ttsModels.value.find((m) => m.id === config.value.tts_model)?.voices ?? [];
  const current = config.value.tts_voice_name;
  return current && voices.length && !voices.includes(current) ? [current, ...voices] : voices;
});

const loadTtsModels = async () => {
  ttsModelsLoading.value = true;
  ttsModelsError.value = false;
  try {
    ttsModels.value = await ttsAPI.listModels();
  } catch (err) {
    ttsModelsError.value = true;
    console.error('Error loading TTS models:', err);
  } finally {
    ttsModelsLoading.value = false;
  }
};

/** Keep a valid voice when switching model: same voice if offered, else the first one. */
const onTtsModelChange = () => {
  const voices = ttsModels.value.find((m) => m.id === config.value.tts_model)?.voices ?? [];
  if (voices.length && !voices.includes(config.value.tts_voice_name)) {
    config.value.tts_voice_name = voices[0];
  }
};

const testTtsVoice = async () => {
  ttsTesting.value = true;
  ttsTestError.value = null;
  try {
    await ttsAPI.preview({
      text: ttsTestText.value.trim(),
      model: config.value.tts_model,
      voice: config.value.tts_voice_name,
      speed: config.value.tts_speaking_rate,
      provider: config.value.tts_provider,
    });
  } catch (err) {
    const detail = (err as { response?: { data?: { detail?: unknown } } }).response?.data?.detail;
    ttsTestError.value = typeof detail === 'string' ? detail : t('setup.tts.testError');
  } finally {
    ttsTesting.value = false;
  }
};

type DwellFeedback = 'fill_bottom' | 'fill_center' | 'ring';

interface EyeTrackingSettings {
  eye_used: string
  dwell_time: number
  dwell_feedback: DwellFeedback
  dwell_start_delay_ms: number
  dwell_grace_ms: number
  selection_cooldown_ms: number
  selection_sound: boolean
  capture_sound: boolean
  show_gaze_cursor: boolean
}

const DEFAULT_EYE_TRACKING: EyeTrackingSettings = {
  eye_used: 'both',
  dwell_time: 2.0,
  dwell_feedback: 'fill_bottom',
  dwell_start_delay_ms: 300,
  dwell_grace_ms: 250,
  selection_cooldown_ms: 750,
  selection_sound: true,
  capture_sound: true,
  show_gaze_cursor: false,
};

const cloneConfig = (c: AppConfig): AppConfig => JSON.parse(JSON.stringify(c)) as AppConfig;

const config = ref<AppConfig>({
  provider: 'openai',
  model: '',
  temperature: 0.7,
  communicate_prompt: '',
  keyboard_prompt: '',
  prompt_session_analysis: '',
  tts_language: 'fr',
  tts_model: DEFAULT_TTS_MODEL,
  tts_provider: '',
  tts_voice_name: DEFAULT_TTS_VOICE,
  tts_speaking_rate: 1.0,
  eye_tracking: { ...DEFAULT_EYE_TRACKING },
  calibration: { ...DEFAULT_CALIBRATION_SETTINGS },
});

const originalConfig = ref<AppConfig>(cloneConfig(config.value));
const isEditMode = ref(false);
const loading = ref(true);
const saving = ref(false);
const error = ref<string | null>(null);
const successMessage = ref<string | null>(null);

const keyboardLayouts = ref<KeyboardLayoutRead[]>([]);
const keyboardLoading = ref(false);
const keyboardSaving = ref(false);
const keyboardError = ref<string | null>(null);
const keyboardSuccess = ref<string | null>(null);
const selectedKeyboardId = ref<number | null>(null);
const keyboardForm = ref({
  name: '',
  description: '',
  rows: 3,
  columns: 3,
  predictive_cells: 0,
  sort_order: 0,
});
const cellsMatrix = ref<string[][]>([]);

const sortedKeyboardLayouts = computed(() =>
  [...keyboardLayouts.value].sort((a, b) => {
    const ao = a.sort_order ?? 0;
    const bo = b.sort_order ?? 0;
    if (ao !== bo) return ao - bo;
    return a.id - b.id;
  }),
);

const loadConfig = async () => {
  try {
    loading.value = true;
    error.value = null;
    successMessage.value = null;
    const data = (await configAPI.get()) as Partial<AppConfig> & {
      prompt?: string
      eye_tracking?: Partial<AppConfig['eye_tracking']>
    };
    const loadedConfig: AppConfig = {
      ...data,
      provider: data.provider || 'openai',
      model: data.model || '',
      temperature: data.temperature ?? 0.7,
      communicate_prompt: data.communicate_prompt || data.prompt || '', // Backward compatibility
      keyboard_prompt: data.keyboard_prompt || '',
      prompt_session_analysis: data.prompt_session_analysis || '',
      tts_language: data.tts_language || 'fr',
      tts_model: data.tts_model || DEFAULT_TTS_MODEL,
      tts_provider: data.tts_provider || '',
      tts_voice_name: data.tts_voice_name || DEFAULT_TTS_VOICE,
      tts_speaking_rate: data.tts_speaking_rate ?? 1.0,
      eye_tracking: { ...DEFAULT_EYE_TRACKING, ...(data.eye_tracking ?? {}) },
      calibration: normalizeCalibrationSettings(data.calibration),
    };
    delete loadedConfig.prompt; // legacy key, migrated to communicate_prompt
    delete loadedConfig.tts_pitch; // removed with Google TTS
    config.value = loadedConfig;
    originalConfig.value = cloneConfig(loadedConfig);
  } catch (err) {
    error.value = err.response?.data?.detail || err.message || t('setup.loadError');
    console.error('Error loading config:', err);
  } finally {
    loading.value = false;
  }
};

const loadKeyboardLayouts = async () => {
  try {
    keyboardLoading.value = true;
    keyboardError.value = null;
    keyboardLayouts.value = await keyboardLayoutsAPI.list();
  } catch (err) {
    keyboardError.value = err instanceof Error ? err.message : t('setup.keyboards.loadError');
  } finally {
    keyboardLoading.value = false;
  }
};

const resetKeyboardForm = () => {
  selectedKeyboardId.value = null;
  keyboardForm.value = {
    name: '',
    description: '',
    rows: 3,
    columns: 3,
    predictive_cells: 0,
    sort_order: 0,
  };
  cellsMatrix.value = buildCellsMatrix(3, 3);
  keyboardError.value = null;
  keyboardSuccess.value = null;
};

const selectKeyboardLayout = (layout: KeyboardLayoutRead) => {
  selectedKeyboardId.value = layout.id;
  keyboardForm.value = {
    name: layout.name,
    description: layout.description || '',
    rows: layout.rows,
    columns: layout.columns,
    predictive_cells: layout.predictive_cells,
    sort_order: layout.sort_order ?? 0,
  };
  cellsMatrix.value = buildCellsMatrix(layout.rows, layout.columns, layout.cells || undefined);
  keyboardError.value = null;
  keyboardSuccess.value = null;
};

const saveKeyboardLayout = async () => {
  keyboardSaving.value = true;
  keyboardError.value = null;
  keyboardSuccess.value = null;
  try {
    const payload: Record<string, unknown> = {
      name: keyboardForm.value.name,
      description: keyboardForm.value.description || null,
      rows: keyboardForm.value.rows,
      columns: keyboardForm.value.columns,
      predictive_cells: keyboardForm.value.predictive_cells,
      cells: cellsMatrix.value,
    };

    if (selectedKeyboardId.value) {
      payload.sort_order = Number(keyboardForm.value.sort_order) || 0;
      await keyboardLayoutsAPI.update(selectedKeyboardId.value, payload);
      keyboardSuccess.value = t('setup.keyboards.updated');
    } else {
      const created = await keyboardLayoutsAPI.create(payload);
      selectedKeyboardId.value = created.id;
      keyboardSuccess.value = t('setup.keyboards.created');
    }
    await loadKeyboardLayouts();
  } catch (err) {
    keyboardError.value = err instanceof Error ? err.message : t('setup.keyboards.saveError');
  } finally {
    keyboardSaving.value = false;
  }
};

const deleteKeyboardLayout = async (layoutId: number) => {
  try {
    keyboardError.value = null;
    keyboardSuccess.value = null;
    await keyboardLayoutsAPI.delete(layoutId);
    if (selectedKeyboardId.value === layoutId) {
      resetKeyboardForm();
    }
    await loadKeyboardLayouts();
    keyboardSuccess.value = t('setup.keyboards.deleted');
  } catch (err) {
    keyboardError.value = err instanceof Error ? err.message : t('setup.keyboards.deleteError');
  }
};

const moveKeyboardLayout = async (layout: KeyboardLayoutRead, direction: 'up' | 'down') => {
  const list = sortedKeyboardLayouts.value;
  const idx = list.findIndex((l) => l.id === layout.id);
  const otherIdx = direction === 'up' ? idx - 1 : idx + 1;
  if (idx < 0 || otherIdx < 0 || otherIdx >= list.length) return;
  const other = list[otherIdx];
  const a = layout.sort_order ?? 0;
  const b = other.sort_order ?? 0;
  keyboardSaving.value = true;
  keyboardError.value = null;
  keyboardSuccess.value = null;
  try {
    await keyboardLayoutsAPI.update(layout.id, { sort_order: b });
    await keyboardLayoutsAPI.update(other.id, { sort_order: a });
    await loadKeyboardLayouts();
    keyboardSuccess.value = t('setup.keyboards.orderUpdated');
  } catch (err) {
    keyboardError.value = err instanceof Error ? err.message : t('setup.keyboards.orderError');
  } finally {
    keyboardSaving.value = false;
  }
};

const buildCellsMatrix = (
  rows: number,
  columns: number,
  existing?: string[][],
): string[][] => {
  const result: string[][] = [];
  for (let r = 0; r < rows; r += 1) {
    const row: string[] = [];
    for (let c = 0; c < columns; c += 1) {
      row.push(existing?.[r]?.[c] ?? '');
    }
    result.push(row);
  }
  return result;
};

const resizeCellsMatrix = () => {
  const rows = Math.max(1, Number(keyboardForm.value.rows));
  const columns = Math.max(1, Number(keyboardForm.value.columns));
  cellsMatrix.value = buildCellsMatrix(rows, columns, cellsMatrix.value);
};

watch(
  () => [keyboardForm.value.rows, keyboardForm.value.columns],
  () => {
    resizeCellsMatrix();
  },
);

const resetCalibrationSettings = () => {
  config.value.calibration = { ...DEFAULT_CALIBRATION_SETTINGS };
};

// ---------------------------------------------------------------- export / import
const SETTINGS_FILE_FORMAT = 'orizon-settings';
const SETTINGS_FILE_VERSION = 1;

interface SettingsFile {
  format: typeof SETTINGS_FILE_FORMAT
  version: number
  exported_at: string
  config: Record<string, unknown>
}

const importInput = ref<HTMLInputElement | null>(null);
const transferring = ref(false);
const transferMessage = ref<{ kind: 'success' | 'error'; text: string } | null>(null);

const isPlainObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const apiErrorDetail = (err: unknown): string | null => {
  const detail = (err as { response?: { data?: { detail?: unknown } } }).response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => (isPlainObject(d) ? `${(d.loc as unknown[] | undefined)?.join('.') ?? ''}: ${d.msg}` : String(d)))
      .join('; ');
  }
  return null;
};

/** Download the saved configuration (as on the server, not unsaved edits) as JSON. */
const exportSettings = async () => {
  transferMessage.value = null;
  transferring.value = true;
  try {
    const current = await configAPI.get();
    const file: SettingsFile = {
      format: SETTINGS_FILE_FORMAT,
      version: SETTINGS_FILE_VERSION,
      exported_at: new Date().toISOString(),
      config: current,
    };
    const blob = new Blob([JSON.stringify(file, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `orizon-settings-${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    transferMessage.value = { kind: 'success', text: t('setup.transfer.exportSuccess') };
  } catch (err) {
    transferMessage.value = {
      kind: 'error',
      text: apiErrorDetail(err) ?? t('setup.transfer.exportError'),
    };
  } finally {
    transferring.value = false;
  }
};

/** Read an exported file and replace the settings with it (after confirmation). */
const onImportFile = async (event: Event) => {
  const input = event.target as HTMLInputElement;
  const fileHandle = input.files?.[0];
  input.value = ''; // allow choosing the same file again
  if (!fileHandle) return;
  transferMessage.value = null;

  let imported: Record<string, unknown>;
  let exportedAt: string | null = null;
  try {
    const parsed: unknown = JSON.parse(await fileHandle.text());
    if (isPlainObject(parsed) && parsed.format === SETTINGS_FILE_FORMAT && isPlainObject(parsed.config)) {
      imported = parsed.config;
      exportedAt = typeof parsed.exported_at === 'string' ? parsed.exported_at : null;
    } else if (isPlainObject(parsed) && 'provider' in parsed && 'eye_tracking' in parsed) {
      imported = parsed; // a raw backend/config.json is accepted too
    } else {
      throw new Error('unrecognised');
    }
  } catch {
    transferMessage.value = { kind: 'error', text: t('setup.transfer.invalidFile') };
    return;
  }

  const when = exportedAt ? new Date(exportedAt).toLocaleString() : t('setup.transfer.unknownDate');
  if (!window.confirm(t('setup.transfer.confirmImport', { file: fileHandle.name, date: when }))) return;

  transferring.value = true;
  try {
    // Fields missing from the file keep their current value (one level deep for sections).
    const current = await configAPI.get();
    const merged: Record<string, unknown> = { ...current };
    for (const [key, value] of Object.entries(imported)) {
      merged[key] = isPlainObject(value) && isPlainObject(current[key])
        ? { ...(current[key] as Record<string, unknown>), ...value }
        : value;
    }
    await configAPI.update(merged);
    await loadConfig();
    transferMessage.value = { kind: 'success', text: t('setup.transfer.importSuccess') };
  } catch (err) {
    transferMessage.value = {
      kind: 'error',
      text: t('setup.transfer.importError', { detail: apiErrorDetail(err) ?? String(err) }),
    };
  } finally {
    transferring.value = false;
  }
};

const enterEditMode = () => {
  // Store current config as original before editing
  originalConfig.value = cloneConfig(config.value);
  isEditMode.value = true;
};

const cancelEdit = () => {
  // Revert to original config
  config.value = cloneConfig(originalConfig.value);
  isEditMode.value = false;
  error.value = null;
  successMessage.value = null;
};

const saveConfig = async () => {
  try {
    saving.value = true;
    error.value = null;
    successMessage.value = null;

    // Validate temperature
    if (config.value.temperature < 0 || config.value.temperature > 2) {
      error.value = t('setup.temperatureRangeError');
      return;
    }

    // Validate TTS model and voice
    if (!config.value.tts_model.trim() || !config.value.tts_voice_name.trim()) {
      error.value = t('setup.tts.voiceRequiredError');
      return;
    }

    // Validate TTS speaking rate
    if (config.value.tts_speaking_rate < 0.25 || config.value.tts_speaking_rate > 4.0) {
      error.value = t('setup.tts.speakingRateRangeError');
      return;
    }

    // Validate eye tracking dwell time
    if (config.value.eye_tracking.dwell_time < 0.5 || config.value.eye_tracking.dwell_time > 10.0) {
      error.value = t('setup.eyeTracking.dwellTimeRangeError');
      return;
    }

    // Validate calibration settings
    const invalidField = findInvalidCalibrationField(config.value.calibration);
    if (invalidField) {
      error.value = t('setup.calibration.rangeError', {
        field: t(`setup.calibration.fields.${invalidField.key}.label`),
        min: invalidField.min,
        max: invalidField.max,
      });
      return;
    }

    await configAPI.update(config.value);
    // Update original config to match saved config
    originalConfig.value = cloneConfig(config.value);
    successMessage.value = t('setup.saveSuccess');

    // Exit edit mode after successful save
    isEditMode.value = false;

    // Clear success message after 3 seconds
    setTimeout(() => {
      successMessage.value = null;
    }, 3000);
  } catch (err) {
    error.value = err.response?.data?.detail || err.message || t('setup.saveError');
    console.error('Error saving config:', err);
  } finally {
    saving.value = false;
  }
};

onMounted(() => {
  loadTtsModels();
  loadConfig();
  loadKeyboardLayouts();
  resizeCellsMatrix();
});
</script>
