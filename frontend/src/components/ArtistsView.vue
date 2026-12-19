<script setup>
import { computed, ref, watch } from 'vue'
import Icon from './Icon.vue'

const props = defineProps({
  artists: { type: Object, default: () => ({}) },
  artist: { type: String, default: null },
  currentTrack: { type: Object, default: null },
})

const emit = defineEmits(['back', 'select-artist', 'select-album', 'play-artist', 'play-album'])

const meta = ref(null)
const metaLoading = ref(false)
const metaError = ref('')
const artistImageFailed = ref(false)
const bioExpanded = ref(false)

let metaRequestId = 0

async function loadArtistMeta() {
  const artist = props.artist
  const request = (metaRequestId += 1)
  meta.value = null
  metaError.value = ''
  artistImageFailed.value = false
  bioExpanded.value = false

  if (!artist) {
    metaLoading.value = false
    return
  }

  metaLoading.value = true
  try {
    const response = await fetch(`/api/artists/${encodeURIComponent(artist)}`)
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json()
    if (request === metaRequestId) meta.value = data
  } catch {
    if (request === metaRequestId) metaError.value = 'Artist metadata unavailable.'
  } finally {
    if (request === metaRequestId) metaLoading.value = false
  }
}

watch(() => props.artist, loadArtistMeta, { immediate: true })

function artistInitials(name) {
  const words = String(name || '').match(/[\p{L}\p{N}]+/gu) ?? []
  if (!words.length) return '?'
  const first = Array.from(words[0])[0]
  const last = words.length > 1 ? Array.from(words[words.length - 1])[0] : ''
  return `${first}${last}`.toUpperCase()
}

function onArtistImageError() {
  artistImageFailed.value = true
}

const artistBio = computed(() => meta.value?.bio || '')
const bioIsLong = computed(() => artistBio.value.length > 220)
const artistGenres = computed(() =>
  Array.isArray(meta.value?.genres) ? meta.value.genres : [],
)
const similarArtists = computed(() =>
  Array.isArray(meta.value?.similar_artists) ? meta.value.similar_artists : [],
)
const artistImageUrl = computed(() =>
  artistImageFailed.value ? '' : meta.value?.image_url || '',
)
const lastfmConfigured = computed(() => Boolean(meta.value?.lastfm_configured))

function normalize(value) {
  return (value || '').trim().toLowerCase()
}

function isCurrentArtist(name) {
  return !!props.currentTrack && normalize(props.currentTrack.artist) === normalize(name)
}

function isCurrentAlbum(card) {
  return (
    !!props.currentTrack &&
    normalize(props.currentTrack.artist) === normalize(props.artist) &&
    normalize(props.currentTrack.album) === normalize(card.name)
  )
}

const GRADIENTS = [
  'from-emerald-700 to-zinc-900',
  'from-fuchsia-700 to-zinc-900',
  'from-sky-700 to-zinc-900',
  'from-amber-600 to-zinc-900',
  'from-rose-700 to-zinc-900',
  'from-indigo-700 to-zinc-900',
]

function gradient(name) {
  let hash = 0
  for (const char of name) hash = (hash + char.codePointAt(0)) % GRADIENTS.length
  return GRADIENTS[hash]
}

function pluralize(count, singular, plural) {
  return `${count} ${count === 1 ? singular : plural}`
}

function onCoverError(event, card) {
  const embedded = card.cover && new URL(card.cover, window.location.href).href

  if (embedded && event.target.src !== embedded) {
    event.target.src = embedded
  } else {
    event.target.style.display = 'none'
  }
}

function artistSummary(name) {
  const albums = props.artists[name]?.albums ?? {}
  const albumCount = Object.keys(albums).length
  const trackCount = Object.values(albums).reduce((sum, list) => sum + list.length, 0)
  return {
    albums: pluralize(albumCount, 'album', 'albums'),
    tracks: pluralize(trackCount, 'track', 'tracks'),
  }
}

const artistNames = computed(() =>
  Object.keys(props.artists).sort((a, b) => a.localeCompare(b)),
)

const albums = computed(() =>
  props.artist ? props.artists[props.artist]?.albums ?? {} : {},
)

const albumCards = computed(() =>
  Object.entries(albums.value)
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([name, list]) => ({
      name,
      count: list.length,
      cover: list.find((track) => track.cover)?.cover ?? null,
      cover_url: list.find((track) => track.cover_url)?.cover_url ?? null,
    })),
)
</script>

<template>
  <section v-if="!artist">
    <header class="py-6 sm:py-8">
      <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">Browse</p>
      <div class="mt-3 flex flex-wrap items-end justify-between gap-4">
        <h1 class="font-display text-3xl font-bold tracking-tight">Artists</h1>
        <span class="rounded-full border border-white/10 px-3 py-1 text-xs tabular-nums text-muted">
          {{ pluralize(artistNames.length, 'artist', 'artists') }}
        </span>
      </div>
    </header>

    <p v-if="!artistNames.length" class="text-sm text-muted">
      No artists yet. Add one from the sidebar.
    </p>

    <div v-else class="grid grid-cols-2 gap-5 md:grid-cols-4 lg:grid-cols-5">
      <article
        v-for="name in artistNames"
        :key="name"
        class="group relative rounded-xl border border-white/10 bg-panel p-5 transition hover:border-white/20"
        :class="isCurrentArtist(name) ? 'ring-1 ring-accent/60' : ''"
      >
        <button
          type="button"
          class="absolute inset-0 z-10 rounded-xl focus-ring"
          :aria-label="`Open ${name}`"
          @click="emit('select-artist', name)"
        />

        <div class="card-cover relative mb-4">
          <div class="relative aspect-square overflow-hidden rounded-full">
            <div
              class="cover-zoom absolute inset-0 flex items-center justify-center bg-gradient-to-br text-3xl font-semibold tracking-tight text-white/85"
              :class="gradient(name)"
              aria-hidden="true"
            >
              {{ artistInitials(name) }}
            </div>
          </div>
          <button
            type="button"
            :aria-label="`Play ${name}`"
            class="card-play hit-target absolute bottom-2 right-2 z-20 inline-flex items-center justify-center rounded-full bg-accent text-black shadow-lg hover:bg-accent-hover focus-ring"
            @click="emit('play-artist', name)"
          >
            <Icon name="play" class="h-4 w-4" />
          </button>
        </div>

        <div class="flex items-start gap-2">
          <h3 class="min-w-0 line-clamp-2 break-words font-semibold">{{ name }}</h3>
          <span
            v-if="isCurrentArtist(name)"
            class="inline-flex shrink-0 items-center text-accent"
            title="Now playing"
            role="img"
            aria-label="Now playing"
          >
            <Icon name="note" class="h-4 w-4" />
          </span>
        </div>
        <p class="flex flex-col gap-0.5 text-xs tabular-nums text-muted">
          <span>{{ artistSummary(name).albums }}</span>
          <span>{{ artistSummary(name).tracks }}</span>
        </p>
      </article>
    </div>
  </section>

  <section v-else>
    <button
      type="button"
      class="hit-target mt-6 inline-flex items-center gap-2 rounded-md text-sm text-muted transition hover:text-white focus-ring"
      @click="emit('back')"
    >
      <Icon name="arrow-left" class="h-4 w-4" /> All artists
    </button>

    <header class="py-6 sm:py-8">
      <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">Artist</p>
      <div class="mt-3 flex flex-wrap items-end justify-between gap-4">
        <h1 class="font-display text-3xl font-bold tracking-tight break-words line-clamp-2">{{ artist }}</h1>
        <span class="rounded-full border border-white/10 px-3 py-1 text-xs tabular-nums text-muted">
          {{ pluralize(albumCards.length, 'album', 'albums') }}
        </span>
      </div>
    </header>

    <div class="mb-8 rounded-xl border border-white/10 bg-panel p-5">
      <div class="flex gap-5">
        <div
          class="relative h-28 w-28 shrink-0 overflow-hidden rounded-full border border-white/10 bg-gradient-to-br"
          :class="gradient(artist)"
        >
          <span
            class="absolute inset-0 flex items-center justify-center text-3xl font-semibold tracking-tight text-white/85"
            aria-hidden="true"
          >
            {{ artistInitials(artist) }}
          </span>
          <img
            v-if="artistImageUrl"
            :src="artistImageUrl"
            :alt="`${artist} portrait`"
            class="relative h-full w-full object-cover"
            @error="onArtistImageError"
          />
        </div>

        <div class="min-w-0 flex-1">
          <p v-if="metaLoading" class="text-sm text-muted">Loading artist metadata…</p>
          <template v-else>
            <template v-if="artistBio">
              <p
                class="whitespace-pre-line text-sm leading-6 text-muted"
                :class="!bioExpanded ? 'line-clamp-4' : ''"
              >
                {{ artistBio }}
              </p>
              <button
                v-if="bioIsLong"
                type="button"
                class="hit-target mt-1 inline-flex items-center rounded-sm text-xs font-medium text-white transition hover:underline hover:underline-offset-2 focus-ring"
                :aria-expanded="bioExpanded"
                @click="bioExpanded = !bioExpanded"
              >
                {{ bioExpanded ? 'Mostra meno' : 'Mostra tutto' }}
              </button>
            </template>
            <p v-else-if="meta && !lastfmConfigured" class="text-xs leading-5 text-muted">
              Artist bio requires a Last.fm API key.
            </p>
            <p v-else class="text-xs leading-5 text-muted">
              {{ metaError || (meta ? 'No artist bio available.' : 'No artist metadata available.') }}
            </p>

            <div v-if="artistGenres.length" class="mt-4 flex flex-wrap gap-1.5">
              <span
                v-for="genre in artistGenres"
                :key="genre"
                class="rounded-full border border-white/10 px-2.5 py-0.5 text-xs text-muted"
              >
                {{ genre }}
              </span>
            </div>

            <div v-if="similarArtists.length" class="mt-3">
              <p class="text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">
                Similar artists
              </p>
              <div class="mt-1.5 flex flex-wrap gap-1.5">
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
          </template>
        </div>
      </div>
    </div>

    <p v-if="!albumCards.length" class="text-sm text-muted">No albums for this artist.</p>

    <div v-else class="grid grid-cols-2 gap-5 md:grid-cols-4 lg:grid-cols-5">
      <article
        v-for="card in albumCards"
        :key="card.name"
        class="group relative rounded-xl border border-white/10 bg-panel p-5 transition hover:border-white/20"
        :class="isCurrentAlbum(card) ? 'ring-1 ring-accent/60' : ''"
      >
        <button
          type="button"
          class="absolute inset-0 z-10 rounded-xl focus-ring"
          :aria-label="`Open ${card.name}`"
          @click="emit('select-album', card.name)"
        />

        <div class="card-cover relative mb-4">
          <div class="relative aspect-square overflow-hidden rounded-lg bg-gradient-to-br" :class="gradient(card.name)">
            <span class="absolute inset-0 flex items-center justify-center text-white/20" aria-hidden="true">
              <Icon name="note" class="h-9 w-9" />
            </span>
            <img
              v-if="card.cover_url || card.cover"
              :key="card.cover_url || card.cover"
              :src="card.cover_url || card.cover"
              :alt="`${card.name} cover`"
              class="cover-zoom relative h-full w-full object-cover"
              @error="onCoverError($event, card)"
            />
          </div>
          <button
            type="button"
            :aria-label="`Play ${card.name}`"
            class="card-play hit-target absolute bottom-2 right-2 z-20 inline-flex items-center justify-center rounded-full bg-accent text-black shadow-lg hover:bg-accent-hover focus-ring"
            @click="emit('play-album', card.name)"
          >
            <Icon name="play" class="h-4 w-4" />
          </button>
        </div>

        <div class="flex items-start gap-2">
          <h3 class="min-w-0 line-clamp-2 break-words font-semibold">{{ card.name }}</h3>
          <span
            v-if="isCurrentAlbum(card)"
            class="inline-flex shrink-0 items-center text-accent"
            title="Now playing"
            role="img"
            aria-label="Now playing"
          >
            <Icon name="note" class="h-4 w-4" />
          </span>
        </div>
        <p class="text-xs tabular-nums text-muted">{{ pluralize(card.count, 'track', 'tracks') }}</p>
      </article>
    </div>
  </section>
</template>
