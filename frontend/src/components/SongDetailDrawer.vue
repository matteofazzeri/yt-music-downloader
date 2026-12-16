<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import AddToPlaylistButton from './AddToPlaylistButton.vue'
import FavoriteButton from './FavoriteButton.vue'
import { formatTime } from '../format.js'

const props = defineProps({
  track: { type: Object, required: true },
  playlists: { type: Array, default: () => [] },
  currentTime: { type: Number, default: 0 },
})

const emit = defineEmits([
  'close',
  'seek',
  'select-artist',
  'select-album',
  'toggle-queue',
  'add-to-playlist',
  'new-playlist',
])

const drawer = ref(null)
const closeButton = ref(null)
const lyricsViewport = ref(null)
const lineButtons = ref([])
const lyrics = ref(null)
const lyricsLoading = ref(false)
const lyricsError = ref('')
const detail = ref(null)
const coverFailed = ref(false)
const coverUsingEmbedded = ref(false)

let requestId = 0
let previousFocus = null

const trackKey = computed(() => props.track?.track_key || props.track?.id || '')
const syncedLines = computed(() => lyrics.value?.synced ?? [])
const plainLyrics = computed(() => lyrics.value?.plain || '')
const instrumental = computed(() => Boolean(lyrics.value?.instrumental))
const genres = computed(() =>
  Array.isArray(detail.value?.genres) ? detail.value.genres : [],
)

const activeLineIndex = computed(() => {
  if (!syncedLines.value.length) return -1

  const nowMs = props.currentTime * 1000
  let active = -1

  for (let index = 0; index < syncedLines.value.length; index += 1) {
    if (syncedLines.value[index].time_ms <= nowMs) active = index
    else break
  }

  return active
})

const coverSrc = computed(() => {
  if (coverFailed.value) return null

  if (coverUsingEmbedded.value) return props.track?.cover || null
  return props.track?.cover_url || props.track?.cover || null
})

function onCoverError() {
  if (
    !coverUsingEmbedded.value &&
    props.track?.cover_url &&
    props.track?.cover
  ) {
    coverUsingEmbedded.value = true
  } else {
    coverFailed.value = true
  }
}

function setLineButton(element, index) {
  if (element) lineButtons.value[index] = element
  else delete lineButtons.value[index]
}

function scrollActiveLine(smooth = true) {
  const viewport = lyricsViewport.value
  const element = lineButtons.value[activeLineIndex.value]

  if (!viewport || !element) return

  const viewportRect = viewport.getBoundingClientRect()
  const elementRect = element.getBoundingClientRect()

  if (elementRect.top < viewportRect.top || elementRect.bottom > viewportRect.bottom) {
    const top =
      viewport.scrollTop +
      (elementRect.top - viewportRect.top) -
      viewport.clientHeight / 3
    viewport.scrollTo({ top: Math.max(0, top), behavior: smooth ? 'smooth' : 'auto' })
  }
}

async function loadLyrics() {
  const key = trackKey.value
  const currentRequest = (requestId += 1)

  lyrics.value = null
  lyricsError.value = ''
  lyricsLoading.value = true
  detail.value = null

  fetch(`/api/tracks/${encodeURIComponent(key)}`)
    .then((response) => (response.ok ? response.json() : null))
    .then((data) => {
      if (currentRequest === requestId) detail.value = data
    })
    .catch(() => {})

  try {
    const response = await fetch(`/api/tracks/${encodeURIComponent(key)}/lyrics`)

    if (currentRequest !== requestId) return

    if (response.status === 404) {
      lyricsError.value = 'No lyrics found for this track.'
      return
    }

    if (!response.ok) throw new Error(`HTTP ${response.status}`)

    const data = await response.json()
    if (currentRequest !== requestId) return

    lyrics.value = data
    await nextTick()
    scrollActiveLine(false)
  } catch {
    if (currentRequest === requestId) {
      lyricsError.value = 'Could not load lyrics. Try again later.'
    }
  } finally {
    if (currentRequest === requestId) lyricsLoading.value = false
  }
}

function seekToLine(line) {
  emit('seek', line.time_ms / 1000)
}

function onKeydown(event) {
  if (event.key !== 'Escape') return
  event.preventDefault()
  emit('close')
}

function onPointerDown(event) {
  if (!drawer.value) return
  if (drawer.value.contains(event.target)) return
  if (event.target instanceof Element && event.target.closest('[role="menu"]')) return
  emit('close')
}

onMounted(() => {
  previousFocus = document.activeElement
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('pointerdown', onPointerDown, true)
  nextTick(() => closeButton.value?.focus())
  loadLyrics()
})

onUnmounted(() => {
  requestId += 1
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('pointerdown', onPointerDown, true)

  if (previousFocus instanceof HTMLElement && previousFocus.isConnected) {
    previousFocus.focus()
  }
})

watch(trackKey, (key, oldKey) => {
  if (!key || key === oldKey) return

  coverFailed.value = false
  coverUsingEmbedded.value = false
  lineButtons.value = []
  if (lyricsViewport.value) lyricsViewport.value.scrollTop = 0
  loadLyrics()
})

watch(activeLineIndex, () => scrollActiveLine(true))
</script>

<template>
  <Teleport to="body">
    <aside
      id="song-detail"
      ref="drawer"
      role="dialog"
      aria-modal="false"
      aria-label="Song detail"
      class="fixed bottom-28 right-3 top-3 z-30 flex w-[calc(100%-1.5rem)] max-w-sm flex-col overflow-hidden rounded-xl border border-white/10 bg-panel"
    >
      <header class="flex items-start justify-between gap-4 border-b border-white/10 px-4 py-3">
        <div class="min-w-0">
          <p class="text-[11px] font-semibold uppercase tracking-[0.3em] text-muted">
            Now playing
          </p>
          <p class="mt-1 truncate text-xs text-muted">Song detail</p>
        </div>
        <button
          ref="closeButton"
          type="button"
          aria-label="Close song detail"
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          @click="emit('close')"
        >
          <svg
            viewBox="0 0 24 24"
            class="h-5 w-5"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            aria-hidden="true"
          >
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
      </header>

      <div class="min-h-0 flex-1 overflow-y-auto">
        <div class="p-4">
          <div class="flex gap-4">
            <div class="relative h-28 w-28 shrink-0 overflow-hidden rounded-lg bg-gradient-to-br from-zinc-700 to-black shadow-lg">
              <span
                class="absolute inset-0 flex items-center justify-center text-white/20"
                aria-hidden="true"
              >
                <svg
                  viewBox="0 0 24 24"
                  class="h-10 w-10"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                >
                  <path d="M9 18V5l12-2v13" />
                  <circle cx="6" cy="18" r="3" />
                  <circle cx="18" cy="16" r="3" />
                </svg>
              </span>
              <img
                v-if="coverSrc"
                :src="coverSrc"
                :alt="`${track.album} cover`"
                class="relative h-full w-full object-cover"
                @error="onCoverError"
              />
            </div>

            <div class="min-w-0 flex-1">
              <h2 class="line-clamp-2 text-lg font-semibold leading-snug">
                {{ track.title }}
              </h2>
              <button
                type="button"
                class="mt-1 block max-w-full truncate rounded-sm text-left text-sm font-medium text-white transition hover:underline hover:underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                @click="emit('select-artist', track.artist)"
              >
                {{ track.artist }}
              </button>
              <button
                type="button"
                class="mt-0.5 block max-w-full truncate rounded-sm text-left text-sm text-muted transition hover:text-white hover:underline hover:underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                @click="emit('select-album', track.artist, track.album)"
              >
                {{ track.album }}
              </button>

              <div class="mt-2 flex flex-wrap gap-1.5">
                <span
                  v-if="track.type"
                  class="rounded-full border border-white/10 px-2.5 py-0.5 text-[11px] text-muted"
                >
                  {{ track.type }}
                </span>
                <span
                  v-if="track.year"
                  class="rounded-full border border-white/10 px-2.5 py-0.5 text-[11px] tabular-nums text-muted"
                >
                  {{ track.year }}
                </span>
              </div>
            </div>
          </div>

          <div class="mt-4 flex items-center gap-1">
            <FavoriteButton :track="track" />
            <AddToPlaylistButton
              :track="track"
              :playlists="playlists"
              @add="emit('add-to-playlist', $event)"
              @create="emit('new-playlist', $event)"
            />
            <button
              type="button"
              aria-label="Open queue"
              title="Queue"
              class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-muted transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-panel"
              @click="emit('toggle-queue')"
            >
              <svg viewBox="0 0 24 24" class="h-5 w-5" fill="currentColor" aria-hidden="true">
                <path d="M15 6H3v2h12V6zm0 4H3v2h12v-2zM3 16h8v-2H3v2zM17 6v8.18c-.31-.11-.65-.18-1-.18-1.66 0-3 1.34-3 3s1.34 3 3 3 3-1.34 3-3V8h3V6h-5z" />
              </svg>
            </button>
          </div>

          <div class="mt-4 border-t border-white/10 pt-3">
            <p class="text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">
              Details
            </p>
            <div class="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
              <span v-if="track.track" class="tabular-nums">Track {{ track.track }}</span>
              <span v-if="track.disc" class="tabular-nums">Disc {{ track.disc }}</span>
              <span class="tabular-nums">{{ formatTime(track.duration, '0:00') }}</span>
            </div>
            <p v-if="genres.length" class="mt-2 text-xs text-muted">
              {{ genres.join(', ') }}
            </p>
          </div>
        </div>

        <section aria-label="Lyrics" class="border-t border-white/10 px-4 py-4">
          <p class="mb-3 text-[11px] font-semibold uppercase tracking-[0.3em] text-muted">
            Lyrics
          </p>

          <p v-if="lyricsLoading" class="text-sm text-muted">Loading lyrics…</p>
          <p v-else-if="lyricsError" class="text-sm text-muted">{{ lyricsError }}</p>
          <p v-else-if="instrumental" class="text-sm text-muted">
            Instrumental track — no lyrics.
          </p>
          <div
            v-else-if="syncedLines.length"
            ref="lyricsViewport"
            class="max-h-72 overflow-y-auto pr-1"
          >
            <ol class="space-y-0.5">
              <li v-for="(line, index) in syncedLines" :key="index">
                <button
                  :ref="(element) => setLineButton(element, index)"
                  type="button"
                  class="block w-full rounded-md px-2 py-1.5 text-left text-sm leading-6 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  :class="
                    index === activeLineIndex
                      ? 'bg-white/5 font-semibold text-white'
                      : 'text-muted hover:bg-white/5 hover:text-white'
                  "
                  :aria-current="index === activeLineIndex ? 'true' : undefined"
                  :title="`Seek to ${formatTime(line.time_ms / 1000)}`"
                  @click="seekToLine(line)"
                >
                  {{ line.text }}
                </button>
              </li>
            </ol>
          </div>
          <p v-else-if="plainLyrics" class="whitespace-pre-line text-sm leading-7 text-muted">
            {{ plainLyrics }}
          </p>
          <p v-else class="text-sm text-muted">No lyrics available for this track.</p>
        </section>
      </div>
    </aside>
  </Teleport>
</template>
