<template>
  <div class="min-h-screen bg-gradient-to-br from-primary-50 via-white to-primary-50 dark:from-gray-900 dark:via-gray-800 dark:to-gray-900">
    <!-- Main Content -->
    <main class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
      <!-- Hero Section -->
      <div class="text-center mb-16">
        <h2 class="text-5xl font-bold text-gray-900 dark:text-white mb-4">
          {{ $t('home.title') }}
        </h2>
        <p class="text-xl text-gray-600 dark:text-gray-300 max-w-3xl mx-auto">
          {{ $t('home.subtitle') }}
        </p>
      </div>

      <!-- Status Card -->
      <div class="bg-white dark:bg-gray-800 rounded-2xl shadow-lg p-8 mb-8 max-w-2xl mx-auto">
        <div class="flex items-center justify-between mb-6">
          <h3 class="text-2xl font-semibold text-gray-900 dark:text-white">{{ $t('home.eyeTrackingStatus') }}</h3>
          <div class="flex items-center space-x-2">
            <div :class="[
              'w-3 h-3 rounded-full',
              isConnected ? 'bg-green-500 animate-pulse' : 'bg-gray-300'
            ]"></div>
            <span class="text-sm font-medium text-gray-600 dark:text-gray-300">
              {{ isConnected ? $t('home.active') : $t('home.inactive') }}
            </span>
          </div>
        </div>
        
        <div class="space-y-4">
          <!-- Connection Status -->
          <div class="flex items-center justify-between p-4 bg-gray-50 dark:bg-gray-700/50 rounded-lg">
            <GazeConnectionStatus :status="connectionStatus" />
            <div class="flex items-center gap-2">
              <button
                v-if="connectionStatus === 'reconnecting'"
                type="button"
                @click="connectWebSocket"
                class="px-4 py-2 text-sm font-medium text-white bg-amber-600 rounded-lg transition-colors hover:bg-amber-700"
              >
                {{ $t('common.retryNow') }}
              </button>
              <button
                type="button"
                @click="onConnectionButton"
                :class="[
                  'px-4 py-2 rounded-lg font-medium transition-colors text-sm text-white',
                  connectionStatus === 'connected' && 'bg-red-600 hover:bg-red-700',
                  connectionStatus === 'disconnected' && 'bg-green-600 hover:bg-green-700',
                  (connectionStatus === 'connecting' || connectionStatus === 'reconnecting')
                    && 'bg-gray-600 hover:bg-gray-700',
                ]"
              >
                {{ connectionButtonLabel }}
              </button>
            </div>
          </div>
          
          <!-- Gaze Data Status -->
          <div v-if="isConnected" class="flex items-center justify-between p-4 bg-gray-50 dark:bg-gray-700/50 rounded-lg">
            <div class="flex items-center space-x-3">
              <svg :class="['w-5 h-5 transition-colors duration-300', gazeStatusColor]" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="3" />
                <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7z" />
              </svg>
              <span class="text-sm font-medium text-gray-700 dark:text-gray-300">
                {{ $t('home.gazeData') }}
              </span>
            </div>
            <div class="flex items-center space-x-2">
              <div :class="[
                'w-2 h-2 rounded-full transition-colors duration-300',
                isReceivingGaze ? 'bg-green-500 animate-pulse' : 'bg-amber-500'
              ]"></div>
              <span class="text-sm font-mono text-gray-600 dark:text-gray-400">{{ gazeStatusLabel }}</span>
            </div>
          </div>

          <!-- Connection Error -->
          <div v-if="error" class="p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg">
            <p class="text-sm text-red-800 dark:text-red-200">{{ error }}</p>
          </div>
        </div>
      </div>

      <!-- Select User and Caregiver Card -->
      <div class="bg-white dark:bg-gray-800 rounded-2xl shadow-lg p-8 mb-8 max-w-2xl mx-auto">
        <div class="flex items-center justify-between mb-6">
          <h3 class="text-2xl font-semibold text-gray-900 dark:text-white">{{ $t('home.selectUser') }}</h3>
        </div>
        
        <div class="grid grid-cols-2 gap-6">
          <!-- User Selection + Info -->
          <div>
            <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('home.selectUserLabel') }}
            </label>
            <select
              v-model="selectedUserId"
              @change="onUserSelected"
              class="w-full px-4 py-3 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500"
            >
              <option value="">{{ $t('home.noUserSelected') }}</option>
              <option
                v-for="user in users"
                :key="user.id"
                :value="user.id"
              >
                {{ user.name }} {{ user.is_active ? '' : `(${$t('users.inactive')})` }}
              </option>
            </select>
            <div v-if="selectedUser" class="mt-3 p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg">
              <div class="flex items-center space-x-3 text-sm text-gray-600 dark:text-gray-400">
                <span v-if="selectedUser.gender">{{ $t('users.gender') }}: {{ $t(`users.gender${selectedUser.gender}`) }}</span>
                <span v-if="selectedUser.age">{{ $t('users.age') }}: {{ selectedUser.age }}</span>
              </div>
            </div>
            <div v-if="loadingUsers" class="mt-2 flex items-center space-x-2">
              <div class="animate-spin rounded-full h-4 w-4 border-b-2 border-primary-600"></div>
              <p class="text-sm text-gray-500">{{ $t('home.loadingUsers') }}</p>
            </div>
            <div v-if="userError" class="mt-2 p-2 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg">
              <p class="text-xs text-red-800 dark:text-red-200">{{ userError }}</p>
            </div>
          </div>

          <!-- Caregiver Selection + Info -->
          <div>
            <label class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              {{ $t('home.selectCaregiverLabel') }}
            </label>
            <select
              v-model="selectedCaregiverId"
              @change="onCaregiverSelected"
              class="w-full px-4 py-3 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500"
            >
              <option value="">{{ $t('home.noCaregiverSelected') }}</option>
              <option
                v-for="caregiver in caregivers"
                :key="caregiver.id"
                :value="caregiver.id"
              >
                {{ caregiver.name }}
              </option>
            </select>
            <div v-if="selectedCaregiver" class="mt-3 p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg">
              <p v-if="selectedCaregiver.gender" class="text-sm text-gray-600 dark:text-gray-400">
                {{ $t('caregivers.gender') }}: {{ $t(`caregivers.gender${selectedCaregiver.gender}`) }}
              </p>
              <p v-if="selectedCaregiver.description" class="text-sm text-gray-600 dark:text-gray-400 mt-1 line-clamp-2">
                {{ selectedCaregiver.description }}
              </p>
            </div>
            <div v-if="loadingCaregivers" class="mt-2 flex items-center space-x-2">
              <div class="animate-spin rounded-full h-4 w-4 border-b-2 border-primary-600"></div>
              <p class="text-sm text-gray-500">{{ $t('home.loadingCaregivers') }}</p>
            </div>
            <div v-if="caregiverError" class="mt-2 p-2 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg">
              <p class="text-xs text-red-800 dark:text-red-200">{{ caregiverError }}</p>
            </div>
          </div>
        </div>
      </div>

    </main>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue';
import { useI18n } from 'vue-i18n';
import { useEyeTracking } from '../composables/useEyeTracking';
import GazeConnectionStatus from '../components/GazeConnectionStatus.vue';
import { eyeTrackingAPI, usersAPI, caregiversAPI } from '@/services/api';

const {
  isConnected,
  connectionStatus,
  gazePoint,
  error,
  connectWebSocket,
  disconnectWebSocket,
} = useEyeTracking();

const { t } = useI18n();

/** Connect when stopped; otherwise disconnect, which also stops pending retries. */
const onConnectionButton = () => {
  if (connectionStatus.value === 'disconnected') {
    connectWebSocket();
  } else {
    disconnectWebSocket();
  }
};

const connectionButtonLabel = computed(() => {
  if (connectionStatus.value === 'connected') return t('common.disconnect');
  if (connectionStatus.value === 'disconnected') return t('common.connect');
  return t('common.stop');
});

const isReceivingGaze = ref(false);
let gazeTimeout: ReturnType<typeof setTimeout> | null = null;

watch(gazePoint, (pt) => {
  if (pt) {
    isReceivingGaze.value = true;
    if (gazeTimeout) clearTimeout(gazeTimeout);
    gazeTimeout = setTimeout(() => { isReceivingGaze.value = false; }, 1000);
  } else {
    isReceivingGaze.value = false;
  }
});

const gazeStatusColor = computed(() => {
  if (!isConnected.value) return 'text-gray-400 dark:text-gray-500';
  if (isReceivingGaze.value) return 'text-green-500';
  return 'text-amber-500';
});

const gazeStatusLabel = computed(() => {
  if (!isConnected.value) return '';
  if (isReceivingGaze.value) {
    const x = gazePoint.value?.x?.toFixed(0) ?? '–';
    const y = gazePoint.value?.y?.toFixed(0) ?? '–';
    return `(${x}, ${y})`;
  }
  return '–';
});

// Local state for backend API tracking (separate from WebSocket connection)
const isTracking = ref(false);

// User selection state
const users = ref([]);
const selectedUserId = ref(null);
const selectedUser = ref(null);
const loadingUsers = ref(false);
const userError = ref(null);
const showUserList = ref(false);

// Caregiver selection state
const caregivers = ref([]);
const selectedCaregiverId = ref(null);
const selectedCaregiver = ref(null);
const loadingCaregivers = ref(false);
const caregiverError = ref(null);

const loadUsers = async () => {
  try {
    loadingUsers.value = true;
    userError.value = null;
    users.value = await usersAPI.list();
  } catch (err) {
    userError.value = err.response?.data?.detail || err.message || 'Failed to load users';
    console.error('Error loading users:', err);
  } finally {
    loadingUsers.value = false;
  }
};

const loadCaregivers = async () => {
  try {
    loadingCaregivers.value = true;
    caregiverError.value = null;
    caregivers.value = await caregiversAPI.list();
  } catch (err) {
    caregiverError.value = err.response?.data?.detail || err.message || 'Failed to load caregivers';
    console.error('Error loading caregivers:', err);
  } finally {
    loadingCaregivers.value = false;
  }
};

const onUserSelected = async () => {
  if (!selectedUserId.value) {
    selectedUser.value = null;
    showUserList.value = false;
    localStorage.removeItem('selectedUserId');
    return;
  }
  
  try {
    const user = await usersAPI.get(selectedUserId.value);
    selectedUser.value = user;
    showUserList.value = false;
    // Store selected user in localStorage for persistence
    localStorage.setItem('selectedUserId', selectedUserId.value.toString());
  } catch (err) {
    userError.value = err.response?.data?.detail || err.message || 'Failed to load user';
    console.error('Error loading user:', err);
  }
};

const onCaregiverSelected = async () => {
  if (!selectedCaregiverId.value) {
    selectedCaregiver.value = null;
    localStorage.removeItem('selectedCaregiverId');
    return;
  }
  
  try {
    const caregiver = await caregiversAPI.get(selectedCaregiverId.value);
    selectedCaregiver.value = caregiver;
    // Store selected caregiver in localStorage for persistence
    localStorage.setItem('selectedCaregiverId', selectedCaregiverId.value.toString());
  } catch (err) {
    caregiverError.value = err.response?.data?.detail || err.message || 'Failed to load caregiver';
    console.error('Error loading caregiver:', err);
  }
};

const toggleTracking = async () => {
  try {
    if (isTracking.value) {
      await eyeTrackingAPI.stop();
    } else {
      await eyeTrackingAPI.start();
    }
    isTracking.value = !isTracking.value;
  } catch (error) {
    console.error('Error toggling eye tracking:', error);
  }
};

onMounted(async () => {
  // Load users and caregivers
  await Promise.all([loadUsers(), loadCaregivers()]);
  
  // Restore previously selected user
  const savedUserId = localStorage.getItem('selectedUserId');
  if (savedUserId) {
    const userId = parseInt(savedUserId);
    const user = users.value.find(u => u.id === userId);
    if (user) {
      selectedUserId.value = userId;
      await onUserSelected();
    }
  }
  
  // Restore previously selected caregiver
  const savedCaregiverId = localStorage.getItem('selectedCaregiverId');
  if (savedCaregiverId) {
    const caregiverId = parseInt(savedCaregiverId);
    const caregiver = caregivers.value.find(c => c.id === caregiverId);
    if (caregiver) {
      selectedCaregiverId.value = caregiverId;
      await onCaregiverSelected();
    }
  }

  // Auto-connect eye tracking unless connected or already (re)connecting
  if (connectionStatus.value === 'disconnected') {
    connectWebSocket();
  }
});
</script>

