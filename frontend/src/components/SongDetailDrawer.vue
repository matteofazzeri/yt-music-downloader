<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import AddToPlaylistButton from './AddToPlaylistButton.vue'
import FavoriteButton from './FavoriteButton.vue'
import Icon from './Icon.vue'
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
  'metadata-updated',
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
const artistImageFailed = ref(false)
const metadataSubmitting = ref(false)
const metadataPolling = ref(false)
const metadataError = ref('')
const metadataBusy = computed(() => metadataSubmitting.value || metadataPolling.value)

let requestId = 0
let previousFocus = null
let metadataRequested = false
let metadataRun = 0
let pollTimer = null

const trackKey = computed(() => props.track?.track_key || props.track?.id || '')
const syncedLines = computed(() => lyrics.value?.synced ?? [])
const plainLyrics = computed(() => lyrics.value?.plain || '')
const instrumental = computed(() => Boolean(lyrics.value?.instrumental))
const genres = computed(() =>
  Array.isArray(detail.value?.genres) ? detail.value.genres : [],
)
const releaseDate = computed(() => detail.value?.release_date || '')
const label = computed(() => detail.value?.label || '')
const credits = computed(() =>
  Array.isArray(detail.value?.credits) ? detail.value.credits : [],
)
const artistBio = computed(() => detail.value?.artist_bio || '')
const similarArtists = computed(() =>
  Array.isArray(detail.value?.similar_artists) ? detail.value.similar_artists : [],
)
const artistImageUrl = computed(() =>
  artistImageFailed.value ? '' : detail.value?.artist_image_url || '',
)
const lastfmConfigured = computed(() => Boolean(detail.value?.lastfm_configured))
const hasExtendedMetadata = computed(() =>
  Boolean(
    genres.value.length ||
      releaseDate.value ||
      label.value ||
      credits.value.length ||
      artistBio.value,
  ),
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
    const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches
    viewport.scrollTo({
      top: Math.max(0, top),
      behavior: smooth && !reducedMotion ? 'smooth' : 'auto',
    })
  }
}

async function loadDetail(allowEnrich = true) {
  const key = trackKey.value
  const currentRequest = requestId

  try {
    const response = await fetch(`/api/tracks/${encodeURIComponent(key)}`)
    if (!response.ok) return
    const data = await response.json()
    if (currentRequest !== requestId) return
    detail.value = data
    if (allowEnrich && !hasExtendedMetadata.value && !metadataRequested) {
      startEnrichment()
    }
  } catch {}
}

function clearMetadataTimer() {
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = null
  }
}

function resetMetadataState() {
  metadataRun += 1
  clearMetadataTimer()
  metadataRequested = false
  metadataSubmitting.value = false
  metadataPolling.value = false
  metadataError.value = ''
}

function pollEnrichment(key, run) {
  return new Promise((resolve) => {
    const deadline = Date.now() + 90000

    const finish = () => {
      pollTimer = null
      resolve()
    }

    const check = async () => {
      if (run !== metadataRun || key !== trackKey.value) {
        finish()
        return
      }

      try {
        const response = await fetch('/api/enrich/status')
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        const status = await response.json()

        if (run !== metadataRun || key !== trackKey.value) {
          finish()
          return
        }

        if (status.running) {
          if (Date.now() > deadline) throw new Error('Metadata update timed out.')
          pollTimer = setTimeout(check, 700)
          return
        }

        metadataPolling.value = false
        metadataSubmitting.value = false
        await loadDetail(false)
        if (run === metadataRun && key === trackKey.value) {
          emit('metadata-updated')
        }
        finish()
      } catch {
        if (run === metadataRun && key === trackKey.value) {
          metadataPolling.value = false
          metadataSubmitting.value = false
          metadataError.value = 'Could not update metadata.'
        }
        finish()
      }
    }

    check()
  })
}

async function startEnrichment(force = false) {
  const key = trackKey.value

  if (!key || metadataBusy.value) return
  if (!force && metadataRequested) return

  const run = (metadataRun += 1)
  metadataRequested = true
  metadataSubmitting.value = true
  metadataPolling.value = false
  metadataError.value = ''

  try {
    const response = await fetch('/api/enrich', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ track_key: key, force }),
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    if (run !== metadataRun || key !== trackKey.value) return

    metadataSubmitting.value = false
    metadataPolling.value = true
    await pollEnrichment(key, run)
  } catch {
    if (run === metadataRun && key === trackKey.value) {
      metadataSubmitting.value = false
      metadataPolling.value = false
      metadataError.value = 'Could not update metadata.'
    }
  }
}

function refreshMetadata() {
  startEnrichment(true)
}

function onArtistImageError() {
  artistImageFailed.value = true
}

async function loadLyrics() {
  const key = trackKey.value
  const currentRequest = (requestId += 1)

  lyrics.value = null
  lyricsError.value = ''
  lyricsLoading.value = true
  detail.value = null
  resetMetadataState()
  artistImageFailed.value = false

  loadDetail()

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
  resetMetadataState()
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
          class="hit-target inline-flex shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-ring"
          @click="emit('close')"
        >
          <Icon name="close" class="h-5 w-5" />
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
                <Icon name="note" class="h-6 w-6" />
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
                class="hit-target flex w-fit max-w-full items-center rounded-sm text-left text-sm font-medium text-white transition hover:underline hover:underline-offset-2 focus-ring"
                @click="emit('select-artist', track.artist)"
              >
                <span class="truncate">{{ track.artist }}</span>
              </button>
              <button
                type="button"
                class="hit-target mt-0.5 flex w-fit max-w-full items-center rounded-sm text-left text-sm text-muted transition hover:text-white hover:underline hover:underline-offset-2 focus-ring"
                @click="emit('select-album', track.artist, track.album)"
              >
                <span class="truncate">{{ track.album }}</span>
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
                <span
                  v-if="releaseDate"
                  class="rounded-full border border-white/10 px-2.5 py-0.5 text-[11px] tabular-nums text-muted"
                >
                  {{ releaseDate }}
                </span>
                <span
                  v-if="label"
                  class="rounded-full border border-white/10 px-2.5 py-0.5 text-[11px] text-muted"
                >
                  {{ label }}
                </span>
              </div>
            </div>
          </div>

          <div class="mt-4 flex items-center gap-2">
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
              class="hit-target inline-flex shrink-0 items-center justify-center rounded-full text-muted transition hover:bg-white/10 hover:text-white focus-ring"
              @click="emit('toggle-queue')"
            >
              <Icon name="queue" class="h-5 w-5" />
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

            <div v-if="genres.length" class="mt-3 flex flex-wrap gap-1.5">
              <span
                v-for="genre in genres"
                :key="genre"
                class="rounded-full border border-white/10 px-2.5 py-0.5 text-[11px] text-muted"
              >
                {{ genre }}
              </span>
            </div>

            <div v-if="credits.length" class="mt-3">
              <p class="text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">
                Credits
              </p>
              <p
                v-for="credit in credits"
                :key="`${credit.name}-${credit.role}`"
                class="mt-1 text-xs leading-5 text-muted"
              >
                <span class="font-medium text-white">{{ credit.name }}</span>
                <span v-if="credit.role && credit.role !== 'artist'">
                  — {{ credit.role }}
                </span>
              </p>
            </div>

            <div class="mt-3 flex flex-wrap items-center gap-2">
              <button
                type="button"
                class="hit-target inline-flex items-center gap-1.5 rounded-md border border-white/10 px-2.5 py-1 text-xs text-muted transition hover:bg-white/10 hover:text-white focus-ring disabled:cursor-wait disabled:opacity-50"
                :disabled="metadataBusy"
                :aria-busy="metadataPolling"
                aria-label="Update metadata"
                @click="refreshMetadata"
              >
                <Icon name="refresh" class="h-4 w-4" />
                {{ metadataPolling ? 'Updating...' : 'Update metadata' }}
              </button>
              <span v-if="metadataError" class="text-xs text-red-300" role="status" aria-live="polite">
                {{ metadataError }}
              </span>
            </div>
            <p v-if="!hasExtendedMetadata && !metadataBusy" class="mt-2 text-xs text-muted">
              No extra metadata yet.
            </p>
          </div>

          <div class="mt-4 border-t border-white/10 pt-3">
            <p class="text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">
              About the artist
            </p>
            <div class="mt-2 flex gap-3">
              <div
                v-if="artistImageUrl"
                class="h-12 w-12 shrink-0 overflow-hidden rounded-full border border-white/10 bg-gradient-to-br from-emerald-700 to-zinc-900"
              >
                <img
                  :src="artistImageUrl"
                  :alt="`${track.artist} portrait`"
                  class="h-full w-full object-cover"
                  @error="onArtistImageError"
                />
              </div>
              <p
                v-if="artistBio"
                class="max-h-28 min-w-0 flex-1 overflow-y-auto whitespace-pre-line pr-1 text-xs leading-5 text-muted"
              >
                {{ artistBio }}
              </p>
              <p v-else class="min-w-0 flex-1 text-xs text-muted">
                {{
                  lastfmConfigured
                    ? 'No artist bio available.'
                    : 'Artist bio requires a Last.fm API key.'
                }}
              </p>
            </div>

            <div v-if="similarArtists.length" class="mt-3">
              <p class="text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">
                Similar artists
              </p>
              <div class="mt-1.5 flex flex-wrap gap-2">
                <button
                  v-for="similar in similarArtists"
                  :key="similar.name"
                  type="button"
                  class="hit-target inline-flex items-center rounded-full border border-white/10 px-2.5 py-0.5 text-xs text-muted transition hover:bg-white/10 hover:text-white focus-ring"
                  @click="emit('select-artist', similar.name)"
                >
                  {{ similar.name }}
                </button>
              </div>
            </div>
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
                  class="hit-target flex w-full items-center rounded-md px-2 py-1.5 text-left text-sm leading-6 transition focus-ring"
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
