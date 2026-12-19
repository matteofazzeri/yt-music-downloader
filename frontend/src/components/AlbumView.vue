<script setup>
import { computed } from 'vue'
import AddToPlaylistButton from './AddToPlaylistButton.vue'
import FavoriteButton from './FavoriteButton.vue'
import Icon from './Icon.vue'
import { formatTime } from '../format.js'

const props = defineProps({
  artist: { type: String, default: '' },
  album: { type: String, default: '' },
  tracks: { type: Array, default: () => [] },
  playlists: { type: Array, default: () => [] },
  currentTrack: { type: Object, default: null },
  shuffle: { type: Boolean, default: false },
})

const emit = defineEmits([
  'back',
  'select-track',
  'play-album',
  'shuffle-album',
  'add-to-playlist',
  'new-playlist',
])

function isCurrent(track) {
  return track.id === props.currentTrack?.id
}

const cover = computed(() => {
  const withCover = props.tracks.find((track) => track.cover)
  return withCover?.cover ?? null
})

const coverUrl = computed(() => {
  const withCoverUrl = props.tracks.find((track) => track.cover_url)
  return withCoverUrl?.cover_url ?? null
})

const year = computed(() => props.tracks.find((track) => track.year)?.year ?? null)
const albumType = computed(() => props.tracks.find((track) => track.type)?.type ?? null)
const releaseDate = computed(
  () => props.tracks.find((track) => track.release_date)?.release_date ?? null,
)
const label = computed(
  () => props.tracks.find((track) => track.label)?.label ?? null,
)
const genres = computed(() => {
  const seen = new Set()
  const list = []
  for (const track of props.tracks) {
    for (const genre of track.genres || []) {
      if (genre && !seen.has(genre)) {
        seen.add(genre)
        list.push(genre)
      }
    }
  }
  return list
})

const totalDuration = computed(() =>
  props.tracks.reduce((sum, track) => sum + (track.duration || 0), 0),
)

const trackCount = computed(() => props.tracks.length)

const isSingles = computed(() => props.album === 'Singles')

const typeLabel = computed(() => {
  if (isSingles.value) return 'Singles'
  if (albumType.value === 'Single') return 'Single'
  return 'Album'
})

function formatTotal(seconds) {
  const minutes = Math.round(seconds / 60)
  if (!minutes) return '0 min'
  if (minutes < 60) return `${minutes} min`
  return `${Math.floor(minutes / 60)} hr ${minutes % 60} min`
}

function onPlayAlbum() {
  emit('play-album', props.album)
}

function onShuffleAlbum() {
  emit('shuffle-album', props.album)
}

function onCoverError(event) {
  const embedded = cover.value && new URL(cover.value, window.location.href).href

  if (embedded && event.target.src !== embedded) {
    event.target.src = embedded
  } else {
    event.target.style.display = 'none'
  }
}
</script>

<template>
  <section>
    <button
      type="button"
      class="hit-target mt-6 inline-flex items-center gap-2 rounded-md text-sm text-muted transition hover:text-white focus-ring"
      @click="emit('back')"
    >
      <Icon name="arrow-left" class="h-4 w-4" /> {{ artist }}
    </button>

    <header class="flex flex-col gap-6 py-6 sm:flex-row sm:items-end sm:gap-8 sm:py-8">
      <div class="group relative h-52 w-52 shrink-0 self-start sm:h-60 sm:w-60">
        <div class="card-cover relative h-full w-full overflow-hidden rounded-lg bg-gradient-to-br from-zinc-700 to-black">
          <span class="absolute inset-0 flex items-center justify-center text-white/20" aria-hidden="true">
            <Icon name="note" class="h-10 w-10" />
          </span>
          <img
            v-if="coverUrl || cover"
            :key="album"
            :src="coverUrl || cover"
            :alt="`${album} cover`"
            class="cover-zoom relative h-full w-full object-cover"
            @error="onCoverError"
          />
        </div>
      </div>

      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-center gap-3">
          <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">{{ typeLabel }}</p>
          <span v-if="year" class="rounded-full border border-white/10 px-2.5 py-0.5 text-xs tabular-nums text-muted">
            {{ year }}
          </span>
        </div>
        <h1 class="mt-3 font-display text-4xl font-bold leading-[1.02] tracking-tight break-words line-clamp-2 sm:text-5xl">{{ album }}</h1>
        <p class="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs tabular-nums text-muted">
          <span>{{ trackCount }} track{{ trackCount !== 1 ? 's' : '' }}</span>
          <span>{{ formatTotal(totalDuration) }}</span>
          <span v-if="releaseDate">{{ releaseDate }}</span>
          <span v-if="label">{{ label }}</span>
        </p>
        <div v-if="genres.length" class="mt-4 flex flex-wrap gap-1.5">
          <span
            v-for="genre in genres"
            :key="genre"
            class="rounded-full border border-white/10 px-2.5 py-0.5 text-xs text-muted"
          >
            {{ genre }}
          </span>
        </div>
        <p v-else-if="!releaseDate && !label" class="mt-3 text-xs text-muted">
          Metadata not enriched yet.
        </p>

        <div class="mt-6 flex flex-wrap items-center gap-3">
          <button
            type="button"
            class="hit-target inline-flex items-center gap-2 rounded-md bg-accent px-4 py-2 text-sm font-semibold text-black transition hover:bg-accent-hover focus-ring disabled:cursor-not-allowed disabled:opacity-50"
            @click="onPlayAlbum"
            :disabled="!trackCount"
            aria-label="Play album"
          >
            <Icon name="play" class="h-4 w-4" />
            Play
          </button>
          <button
            type="button"
            :aria-pressed="shuffle"
            class="hit-target inline-flex items-center gap-2 rounded-md border border-white/10 px-4 py-2 text-sm font-medium text-white transition hover:bg-white/10 focus-ring disabled:cursor-not-allowed disabled:opacity-50"
            :class="shuffle ? 'text-accent' : ''"
            @click="onShuffleAlbum"
            :disabled="!trackCount"
            aria-label="Shuffle album"
          >
            <svg viewBox="0 0 24 24" class="h-4 w-4" fill="currentColor" aria-hidden="true">
              <path d="M10.59 9.17 5.41 4 4 5.41l5.17 5.17 1.42-1.41zM14.5 4l2.04 2.04L4 18.59 5.41 20 17.96 7.46 20 9.5V4h-5.5zm.33 9.41-1.41 1.41 3.13 3.13L14.5 20H20v-5.5l-2.04 2.04-3.13-3.13z" />
            </svg>
            Shuffle
          </button>
        </div>
      </div>
    </header>

    <ol class="space-y-1">
      <li v-for="(track, index) in tracks" :key="track.id">
        <div
          class="flex items-center gap-2 rounded-md pr-1 transition hover:bg-white/10"
          :class="isCurrent(track) ? 'bg-white/5' : ''"
        >
          <button
            type="button"
            class="group flex min-w-0 flex-1 items-center gap-4 py-2.5 pl-3 text-left text-sm focus-ring"
            :aria-current="isCurrent(track) ? 'true' : undefined"
            @click="emit('select-track', track)"
          >
            <span
              v-if="isCurrent(track)"
              class="flex w-6 shrink-0 items-center justify-end text-accent group-hover:hidden group-focus-visible:hidden"
              title="Now playing"
              aria-hidden="true"
            >
              <Icon name="note" class="h-4 w-4" />
            </span>
            <span
              v-else
              class="w-6 shrink-0 text-right text-xs tabular-nums text-muted group-hover:hidden group-focus-visible:hidden"
            >{{ track.track || index + 1 }}</span>
            <span class="hidden w-6 shrink-0 items-center justify-end text-accent group-hover:inline-flex group-focus-visible:inline-flex" aria-hidden="true">
              <Icon name="play" class="h-4 w-4" />
            </span>
            <span class="min-w-0 flex-1">
              <span class="line-clamp-2 break-words font-medium">{{ track.title }}</span>
              <span class="block truncate text-xs text-muted sm:hidden">{{ artist }}</span>
            </span>
            <span class="w-12 shrink-0 text-right text-xs tabular-nums text-muted">
              {{ formatTime(track.duration) }}
            </span>
          </button>
          <AddToPlaylistButton
            :track="track"
            :playlists="playlists"
            @add="emit('add-to-playlist', $event)"
            @create="emit('new-playlist', $event)"
          />
          <FavoriteButton :track="track" />
        </div>
      </li>
    </ol>
  </section>
</template>
