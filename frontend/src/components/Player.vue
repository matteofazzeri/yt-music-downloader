<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import Icon from './Icon.vue'
import { formatTime } from '../format.js'

const props = defineProps({
  track: { type: Object, default: null },
  hasPrevious: { type: Boolean, default: false },
  hasNext: { type: Boolean, default: false },
  shuffle: { type: Boolean, default: false },
  repeat: { type: String, default: 'off' },
  queueOpen: { type: Boolean, default: false },
})

const emit = defineEmits([
  'previous',
  'next',
  'ended',
  'timeupdate',
  'open-detail',
  'toggle-shuffle',
  'cycle-repeat',
  'toggle-queue',
])

const VOLUME_KEY = 'lta.volume'
const MUTED_KEY = 'lta.muted'
const DEFAULT_TITLE = 'yt-music-downloader'

const SHUFFLE_PATH =
  'M10.59 9.17 5.41 4 4 5.41l5.17 5.17 1.42-1.41zM14.5 4l2.04 2.04L4 18.59 5.41 20 17.96 7.46 20 9.5V4h-5.5zm.33 9.41-1.41 1.41 3.13 3.13L14.5 20H20v-5.5l-2.04 2.04-3.13-3.13z'
const REPEAT_ALL_PATH =
  'M7 7h10v3l4-4-4-4v3H5v6h2V7zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2v4z'
const REPEAT_ONE_PATH =
  'M7 7h10v3l4-4-4-4v3H5v6h2V7zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2v4zm-4-2V9h-1l-2 1v1h1.5v4H13z'
const VOLUME_ON_PATH =
  'M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02zM14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z'
const VOLUME_OFF_PATH =
  'M16.5 12c0-1.77-1.02-3.29-2.5-4.03v2.21l2.45 2.45c.03-.2.05-.41.05-.63zm2.5 0c0 .94-.2 1.82-.54 2.64l1.51 1.51C20.63 14.91 21 13.5 21 12c0-4.28-2.99-7.86-7-8.77v2.06c2.89.86 5 3.54 5 6.71zM4.27 3 3 4.27 7.73 9H3v6h4l5 5v-6.73l4.25 4.25c-.67.52-1.42.93-2.25 1.18v2.06c1.38-.31 2.63-.95 3.69-1.81L19.73 21 21 19.73l-9-9L4.27 3zM12 4 9.91 6.09 12 8.18V4z'

const audio = ref(null)
const queueButton = ref(null)
const playing = ref(false)
const currentTime = ref(0)
const duration = ref(0)
const coverFailed = ref(false)
const coverUsingEmbedded = ref(false)

const coverSrc = computed(() => {
  if (coverFailed.value) return null
  if (coverUsingEmbedded.value) return props.track?.cover || null
  return props.track?.cover_url || props.track?.cover || null
})

function onCoverError() {
  if (!coverUsingEmbedded.value && props.track?.cover_url && props.track?.cover) {
    coverUsingEmbedded.value = true
  } else {
    coverFailed.value = true
  }
}

function storedVolume() {
  const stored = localStorage.getItem(VOLUME_KEY)
  if (stored === null) return 1

  const value = Number(stored)
  return Number.isFinite(value) && value >= 0 && value <= 1 ? value : 1
}

const volume = ref(storedVolume())
const muted = ref(localStorage.getItem(MUTED_KEY) === '1')
const volumePath = computed(() =>
  muted.value || volume.value === 0 ? VOLUME_OFF_PATH : VOLUME_ON_PATH,
)

function applyVolume() {
  if (!audio.value) return
  audio.value.volume = volume.value
  audio.value.muted = muted.value
}

function onVolumeInput(event) {
  volume.value = Number(event.target.value)
  if (muted.value && volume.value > 0) muted.value = false
}

function toggleMute() {
  muted.value = !muted.value
}

watch([volume, muted], () => {
  applyVolume()
  localStorage.setItem(VOLUME_KEY, String(volume.value))
  localStorage.setItem(MUTED_KEY, muted.value ? '1' : '0')
})

const TEST_MODE =
  window.location.search.includes('test=1') || window.__LTA_TEST__ === true

function playAudio(element) {
  if (!element) return
  if (TEST_MODE) element.muted = true
  element.play().catch(() => {})
}

function togglePlay() {
  const element = audio.value
  if (!element || !props.track) return

  if (element.paused) {
    playAudio(element)
  } else {
    element.pause()
  }
}

function replay() {
  const element = audio.value
  if (!element) return

  element.currentTime = 0
  playAudio(element)
}

function seekTo(seconds) {
  const element = audio.value
  if (!element) return

  const value = Math.max(0, Number(seconds) || 0)
  const target = Number.isFinite(element.duration)
    ? Math.min(value, element.duration)
    : value
  element.currentTime = target
  currentTime.value = target
  emit('timeupdate', target)
}

function seek(event) {
  seekTo(Number(event.target.value))
}

function onTimeUpdate() {
  if (!audio.value) return
  currentTime.value = audio.value.currentTime
  emit('timeupdate', currentTime.value)
}

function onLoadedMetadata() {
  const element = audio.value
  duration.value =
    element && Number.isFinite(element.duration) ? element.duration : props.track?.duration ?? 0
}

function onEnded() {
  playing.value = false
  emit('ended')
}

function updateMediaSession() {
  const track = props.track
  document.title = track ? `${track.title} — ${track.artist}` : DEFAULT_TITLE

  if (!('mediaSession' in navigator)) return

  if (!track) {
    navigator.mediaSession.metadata = null
    navigator.mediaSession.playbackState = 'none'
    return
  }

  const artworkSrc = track.cover_url || track.cover
  if (typeof MediaMetadata !== 'undefined') {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: track.title || '',
      artist: track.artist || '',
      album: track.album || '',
      artwork: artworkSrc
        ? [{ src: new URL(artworkSrc, window.location.href).href }]
        : [],
    })
  }
}

function setActionHandler(action, handler) {
  try {
    navigator.mediaSession.setActionHandler(action, handler)
  } catch {
    // Unsupported action in this browser.
  }
}

const INTERACTIVE_SELECTOR =
  'button, a, [role="button"], input, textarea, select, [contenteditable]:not([contenteditable="false"])'

function isInteractiveTarget(target) {
  if (!(target instanceof Element)) return false
  return (
    (target instanceof HTMLElement && target.isContentEditable) ||
    Boolean(target.closest(INTERACTIVE_SELECTOR))
  )
}

function onKeydown(event) {
  if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return
  if (isInteractiveTarget(event.target)) return

  const target = event.target instanceof Element ? event.target : null

  if (event.code === 'Space') {
    // Inside floating panels, let Space activate the focused control natively.
    if (target?.closest('#queue-panel, #song-detail')) return
    if (!props.track || event.repeat) return
    event.preventDefault()
    togglePlay()
  } else if (event.key === 'ArrowRight') {
    if (!props.hasNext) return
    event.preventDefault()
    emit('next')
  } else if (event.key === 'ArrowLeft') {
    if (!props.hasPrevious) return
    event.preventDefault()
    emit('previous')
  }
}

watch(
  () => props.track?.id,
  async () => {
    coverFailed.value = false
    coverUsingEmbedded.value = false
    currentTime.value = 0
    duration.value = props.track?.duration ?? 0
    playing.value = false
    emit('timeupdate', 0)

    await nextTick()
    if (!audio.value || !props.track) return

    audio.value.currentTime = 0
    playAudio(audio.value)
  },
)

watch(() => props.track, updateMediaSession, { immediate: true })

watch(playing, (value) => {
  if ('mediaSession' in navigator) {
    navigator.mediaSession.playbackState = value ? 'playing' : 'paused'
  }
})

onMounted(() => {
  applyVolume()
  window.addEventListener('keydown', onKeydown)

  if ('mediaSession' in navigator) {
    setActionHandler('play', () => playAudio(audio.value))
    setActionHandler('pause', () => audio.value?.pause())
    setActionHandler('previoustrack', () => emit('previous'))
    setActionHandler('nexttrack', () => emit('next'))
  }
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
  document.title = DEFAULT_TITLE

  if ('mediaSession' in navigator) {
    for (const action of ['play', 'pause', 'previoustrack', 'nexttrack']) {
      setActionHandler(action, null)
    }
    navigator.mediaSession.metadata = null
  }
})

function focusQueueToggle() {
  queueButton.value?.focus()
}

defineExpose({
  replay,
  focusQueueToggle,
  seekTo,
  play: () => playAudio(audio.value),
})
</script>

<template>
  <footer class="border-t border-white/10 bg-panel/95 backdrop-blur">
    <div class="mx-auto flex h-24 max-w-[1600px] items-center gap-3 px-4 sm:gap-6">
      <button
        v-if="track"
        type="button"
        aria-label="Open song detail"
        title="Open song detail"
        class="hit-target group flex min-w-0 flex-1 items-center gap-3 rounded-md p-1 text-left transition hover:bg-white/5 focus-ring sm:w-1/4 sm:flex-none"
        @click="emit('open-detail')"
      >
        <span class="relative block h-10 w-10 shrink-0 overflow-hidden rounded-md bg-gradient-to-br from-emerald-800 to-zinc-900 sm:h-14 sm:w-14">
          <span class="absolute inset-0 flex items-center justify-center text-white/20" aria-hidden="true">
            <Icon name="note" class="h-5 w-5 sm:h-6 sm:w-6" />
          </span>
          <img
            v-if="coverSrc"
            :src="coverSrc"
            :alt="`${track.album} cover`"
            class="cover-zoom relative h-full w-full object-cover"
            @error="onCoverError"
          />
        </span>
        <span class="min-w-0 flex-1">
          <span class="block truncate text-sm font-medium group-hover:underline group-hover:underline-offset-2">
            {{ track.title }}
          </span>
          <span class="block truncate text-xs text-muted">
            {{ track.artist || 'Pick a track' }}
          </span>
        </span>
      </button>
      <div v-else class="flex min-w-0 flex-1 items-center gap-3 sm:w-1/4 sm:flex-none">
        <div class="relative h-10 w-10 shrink-0 overflow-hidden rounded-md bg-gradient-to-br from-emerald-800 to-zinc-900 sm:h-14 sm:w-14">
          <span class="absolute inset-0 flex items-center justify-center text-white/20" aria-hidden="true">
            <Icon name="note" class="h-5 w-5 sm:h-6 sm:w-6" />
          </span>
        </div>
        <div class="min-w-0 flex-1">
          <p class="truncate text-sm font-medium">Nothing playing</p>
          <p class="truncate text-xs text-muted">Pick a track</p>
        </div>
      </div>

      <div class="flex min-w-0 flex-1 flex-col items-center gap-1 sm:gap-2">
        <div class="flex items-center gap-2 text-muted sm:gap-4">
          <button
            type="button"
            :aria-label="shuffle ? 'Shuffle on' : 'Shuffle off'"
            :aria-pressed="shuffle"
            title="Shuffle"
            class="hit-target hidden items-center justify-center rounded-md transition hover:text-white focus-ring sm:inline-flex"
            :class="shuffle ? 'text-accent' : 'text-muted'"
            @click="emit('toggle-shuffle')"
          >
            <svg viewBox="0 0 24 24" class="h-4 w-4" fill="currentColor" aria-hidden="true">
              <path :d="SHUFFLE_PATH" />
            </svg>
          </button>

          <button
            type="button"
            aria-label="Previous track"
            :disabled="!track || !hasPrevious"
            class="hit-target inline-flex items-center justify-center rounded-md text-muted transition hover:text-white focus-ring disabled:cursor-not-allowed disabled:opacity-30 disabled:hover:text-muted"
            @click="emit('previous')"
          >
            <Icon name="previous" class="h-5 w-5" />
          </button>

          <button
            type="button"
            :aria-label="playing ? 'Pause' : 'Play'"
            :disabled="!track"
            class="hit-target inline-flex items-center justify-center rounded-full bg-white text-black transition hover:scale-105 motion-reduce:hover:scale-100 disabled:cursor-not-allowed disabled:opacity-40 focus-ring"
            @click="togglePlay"
          >
            <Icon :name="playing ? 'pause' : 'play'" class="h-5 w-5" />
          </button>

          <button
            type="button"
            aria-label="Next track"
            :disabled="!track || !hasNext"
            class="hit-target inline-flex items-center justify-center rounded-md text-muted transition hover:text-white focus-ring disabled:cursor-not-allowed disabled:opacity-30 disabled:hover:text-muted"
            @click="emit('next')"
          >
            <Icon name="next" class="h-5 w-5" />
          </button>

          <button
            type="button"
            :aria-label="
              repeat === 'one' ? 'Repeat one' : repeat === 'all' ? 'Repeat all' : 'Repeat off'
            "
            :aria-pressed="repeat !== 'off'"
            :title="repeat === 'one' ? 'Repeat one' : repeat === 'all' ? 'Repeat all' : 'Repeat off'"
            class="hit-target hidden items-center justify-center rounded-md transition hover:text-white focus-ring sm:inline-flex"
            :class="repeat !== 'off' ? 'text-accent' : 'text-muted'"
            @click="emit('cycle-repeat')"
          >
            <svg viewBox="0 0 24 24" class="h-4 w-4" fill="currentColor" aria-hidden="true">
              <path :d="repeat === 'one' ? REPEAT_ONE_PATH : REPEAT_ALL_PATH" />
            </svg>
          </button>

          <button
            ref="queueButton"
            type="button"
            aria-label="Queue"
            aria-controls="queue-panel"
            :aria-expanded="queueOpen"
            title="Queue"
            class="hit-target hidden items-center justify-center rounded-md transition hover:text-white focus-ring sm:inline-flex"
            :class="queueOpen ? 'text-accent' : 'text-muted'"
            @click="emit('toggle-queue')"
          >
            <Icon name="queue" class="h-4 w-4" />
          </button>
        </div>

        <div class="flex w-full min-w-0 max-w-xl items-center gap-2 text-xs text-muted sm:gap-3">
          <span class="w-10 shrink-0 text-right tabular-nums">{{ formatTime(currentTime, '0:00') }}</span>
          <input
            type="range"
            min="0"
            :max="duration || 0"
            step="0.1"
            :value="currentTime"
            aria-label="Seek"
            class="hit-target w-full min-w-0 flex-1 cursor-pointer rounded-sm accent-accent focus-ring"
            @input="seek"
          />
          <span class="w-10 shrink-0 tabular-nums">{{ formatTime(duration, '0:00') }}</span>
        </div>
      </div>

      <div class="hidden w-1/4 items-center justify-end gap-2 sm:flex">
        <button
          type="button"
          :aria-label="muted ? 'Unmute' : 'Mute'"
          :aria-pressed="muted"
          class="hit-target inline-flex items-center justify-center rounded-md text-muted transition hover:text-white focus-ring"
          @click="toggleMute"
        >
          <svg viewBox="0 0 24 24" class="h-5 w-5" fill="currentColor" aria-hidden="true">
            <path :d="volumePath" />
          </svg>
        </button>
        <input
          type="range"
          min="0"
          max="1"
          step="0.01"
          :value="volume"
          aria-label="Volume"
          class="hit-target w-24 cursor-pointer accent-accent focus-ring"
          @input="onVolumeInput"
        />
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
