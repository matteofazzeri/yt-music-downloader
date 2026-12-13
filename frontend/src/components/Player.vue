<script setup>
import { nextTick, ref, watch } from 'vue'
import { formatTime } from '../format.js'

const props = defineProps({
  track: { type: Object, default: null },
  hasPrevious: { type: Boolean, default: false },
  hasNext: { type: Boolean, default: false },
})

const emit = defineEmits(['previous', 'next'])

const audio = ref(null)
const playing = ref(false)
const currentTime = ref(0)
const duration = ref(0)

function togglePlay() {
  const element = audio.value
  if (!element || !props.track) return

  if (element.paused) {
    element.play().catch(() => {})
  } else {
    element.pause()
  }
}

function seek(event) {
  const element = audio.value
  if (!element) return

  element.currentTime = Number(event.target.value)
}

function onTimeUpdate() {
  if (audio.value) currentTime.value = audio.value.currentTime
}

function onLoadedMetadata() {
  const element = audio.value
  duration.value =
    element && Number.isFinite(element.duration) ? element.duration : props.track?.duration ?? 0
}

function onEnded() {
  playing.value = false
  emit('next')
}

watch(
  () => props.track?.id,
  async () => {
    currentTime.value = 0
    duration.value = props.track?.duration ?? 0
    playing.value = false

    await nextTick()
    if (!audio.value || !props.track) return

    audio.value.currentTime = 0
    audio.value.play().catch(() => {})
  },
)
</script>

<template>
  <footer class="border-t border-white/10 bg-panel/95 backdrop-blur">
    <div class="mx-auto flex h-24 max-w-[1600px] items-center gap-6 px-4">
      <div class="flex w-1/4 min-w-0 items-center gap-3">
        <img
          v-if="track?.cover"
          :src="track.cover"
          :alt="`${track.album} cover`"
          class="h-14 w-14 shrink-0 rounded-md object-cover"
        />
        <div v-else class="h-14 w-14 shrink-0 rounded-md bg-gradient-to-br from-emerald-800 to-zinc-900" />
        <div class="min-w-0">
          <p class="truncate text-sm font-medium">{{ track?.title || 'Nothing playing' }}</p>
          <p class="truncate text-xs text-muted">{{ track?.artist || 'Pick a track' }}</p>
        </div>
      </div>

      <div class="flex flex-1 flex-col items-center gap-2">
        <div class="flex items-center gap-5 text-muted">
          <button
            type="button"
            aria-label="Previous track"
            :disabled="!track || !hasPrevious"
            class="text-lg transition hover:text-white disabled:cursor-not-allowed disabled:opacity-30 disabled:hover:text-muted"
            @click="emit('previous')"
          >
            ⏮
          </button>

          <button
            type="button"
            :aria-label="playing ? 'Pause' : 'Play'"
            :disabled="!track"
            class="flex h-10 w-10 items-center justify-center rounded-full bg-white text-sm text-black transition hover:scale-105 disabled:cursor-not-allowed disabled:opacity-40"
            @click="togglePlay"
          >
            {{ playing ? '❚❚' : '▶' }}
          </button>

          <button
            type="button"
            aria-label="Next track"
            :disabled="!track || !hasNext"
            class="text-lg transition hover:text-white disabled:cursor-not-allowed disabled:opacity-30 disabled:hover:text-muted"
            @click="emit('next')"
          >
            ⏭
          </button>
        </div>

        <div class="flex w-full max-w-xl items-center gap-3 text-[11px] text-muted">
          <span class="w-10 text-right tabular-nums">{{ formatTime(currentTime, '0:00') }}</span>
          <input
            type="range"
            min="0"
            :max="duration || 0"
            step="0.1"
            :value="currentTime"
            aria-label="Seek"
            class="w-full flex-1 cursor-pointer accent-accent"
            @input="seek"
          />
          <span class="w-10 tabular-nums">{{ formatTime(duration, '0:00') }}</span>
        </div>
      </div>
    </div>

    <audio
      ref="audio"
      :src="track?.stream"
      preload="metadata"
      @play="playing = true"
      @pause="playing = false"
      @timeupdate="onTimeUpdate"
      @loadedmetadata="onLoadedMetadata"
      @ended="onEnded"
    />
  </footer>
</template>
