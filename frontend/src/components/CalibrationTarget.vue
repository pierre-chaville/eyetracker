<template>
  <!-- Zero-size anchor: every layer is centered on the parent's position -->
  <div class="relative w-0 h-0">
    <!-- Attractor: animated flower (also shown, fading, while shrinking during stabilization) -->
    <div
      v-if="flowerOpacity > 0"
      class="cal-layer"
      :style="{ width: `${diameter}px`, height: `${diameter}px`, opacity: flowerOpacity }"
    >
      <div :class="['w-full h-full', palette.outerAnim]">
        <svg viewBox="-100 -100 200 200" class="w-full h-full overflow-visible">
          <circle r="96" fill="none" :stroke="palette.ring" stroke-opacity="0.35" stroke-width="4" />
          <circle r="86" fill="none" :stroke="palette.ring" stroke-opacity="0.75" stroke-width="5" />
          <g :class="palette.spinAnim">
            <ellipse
              v-for="i in PETAL_COUNT"
              :key="i"
              cx="0"
              cy="-47"
              rx="17"
              ry="35"
              :fill="i % 2 === 0 ? palette.petalA : palette.petalB"
              :transform="`rotate(${(i * 360) / PETAL_COUNT})`"
            />
          </g>
          <circle r="34" :fill="palette.core" />
          <circle r="11" fill="#ffffff" />
        </svg>
      </div>
    </div>

    <!-- Fixation: shrinking disk + donut progress (remaining time) -->
    <template v-if="phase === 'stabilize' || phase === 'acquire'">
      <div class="cal-layer" :style="{ width: `${ringDiameter}px`, height: `${ringDiameter}px` }">
        <svg viewBox="-100 -100 200 200" class="w-full h-full">
          <circle r="90" fill="none" stroke="#64748b" stroke-width="10" />
          <circle
            r="90"
            fill="none"
            stroke="#fbbf24"
            stroke-width="10"
            stroke-linecap="round"
            :stroke-dasharray="`${RING_CIRCUMFERENCE * clampedProgress} ${RING_CIRCUMFERENCE}`"
            transform="rotate(-90)"
          />
        </svg>
      </div>
      <div
        class="cal-layer"
        :style="{ width: `${diameter}px`, height: `${diameter}px`, opacity: 1 - flowerOpacity }"
      >
        <svg viewBox="-100 -100 200 200" class="w-full h-full">
          <circle r="100" fill="#fbbf24" />
          <circle r="32" fill="#ffffff" />
        </svg>
      </div>
    </template>

    <!-- Reward: green check with rays -->
    <div
      v-if="phase === 'reward'"
      class="cal-layer"
      :style="{ width: `${rewardDiameter}px`, height: `${rewardDiameter}px` }"
    >
      <svg viewBox="-100 -100 200 200" class="w-full h-full overflow-visible cal-pop">
        <g class="cal-rays">
          <line
            v-for="i in 8"
            :key="i"
            x1="0"
            y1="-66"
            x2="0"
            y2="-88"
            stroke="#86efac"
            stroke-width="9"
            stroke-linecap="round"
            :transform="`rotate(${i * 45})`"
          />
        </g>
        <circle r="50" fill="#4ade80" />
        <path
          d="M -24 2 L -7 19 L 26 -16"
          fill="none"
          stroke="#14532d"
          stroke-width="11"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { CalibrationPhase } from '../utils/calibrationSettings';

const props = defineProps<{
  phase: CalibrationPhase
  /** Current diameter of the flower / disk (px) */
  diameter: number
  /** Diameter of the donut ring (px) */
  ringDiameter: number
  /** Diameter of the reward icon incl. rays (px) */
  rewardDiameter: number
  /** 0..1 fill of the donut */
  progress: number
  /** 0..1 opacity of the flower (fades to the disk while shrinking) */
  flowerOpacity: number
  /** Attractor look, changed when the user does not look at the target */
  variant: number
}>();

const PETAL_COUNT = 12;
const RING_CIRCUMFERENCE = 2 * Math.PI * 90;

const PALETTES = [
  { petalA: '#fbbf24', petalB: '#fb923c', core: '#fde047', ring: '#d4a017', outerAnim: 'cal-pulse', spinAnim: 'cal-spin-slow' },
  { petalA: '#f472b6', petalB: '#c084fc', core: '#fde68a', ring: '#e879f9', outerAnim: 'cal-bounce', spinAnim: 'cal-spin-fast' },
  { petalA: '#38bdf8', petalB: '#34d399', core: '#fef08a', ring: '#22d3ee', outerAnim: 'cal-wiggle', spinAnim: 'cal-spin-reverse' },
];

const palette = computed(() => PALETTES[((props.variant % PALETTES.length) + PALETTES.length) % PALETTES.length]);
const clampedProgress = computed(() => Math.min(1, Math.max(0, props.progress)));
</script>

<style scoped>
.cal-layer {
  position: absolute;
  left: 0;
  top: 0;
  transform: translate(-50%, -50%);
  pointer-events: none;
}

.cal-spin-slow,
.cal-spin-fast,
.cal-spin-reverse {
  transform-box: fill-box;
  transform-origin: center;
}
.cal-spin-slow { animation: cal-spin 10s linear infinite; }
.cal-spin-fast { animation: cal-spin 3.5s linear infinite; }
.cal-spin-reverse { animation: cal-spin 6s linear infinite reverse; }

.cal-pulse { animation: cal-pulse 1.8s ease-in-out infinite; }
.cal-bounce { animation: cal-bounce 0.8s ease-in-out infinite; }
.cal-wiggle { animation: cal-wiggle 0.7s ease-in-out infinite; }

.cal-pop { animation: cal-pop 0.35s cubic-bezier(0.34, 1.56, 0.64, 1) both; }
.cal-rays {
  transform-box: fill-box;
  transform-origin: center;
  animation: cal-rays 0.6s ease-out both;
}

@keyframes cal-spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
@keyframes cal-pulse {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.08); }
}
@keyframes cal-bounce {
  0%, 100% { transform: scale(0.9); }
  50% { transform: scale(1.15); }
}
@keyframes cal-wiggle {
  0%, 100% { transform: rotate(-12deg) scale(1); }
  50% { transform: rotate(12deg) scale(1.1); }
}
@keyframes cal-pop {
  0% { transform: scale(0.3); opacity: 0; }
  100% { transform: scale(1); opacity: 1; }
}
@keyframes cal-rays {
  0% { transform: scale(0.6) rotate(-20deg); opacity: 0; }
  100% { transform: scale(1) rotate(0deg); opacity: 1; }
}
</style>
