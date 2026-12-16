<script setup>
import AddToPlaylistButton from './AddToPlaylistButton.vue'
import FavoriteButton from './FavoriteButton.vue'
import { formatTime } from '../format.js'

const props = defineProps({
  tracks: { type: Array, default: () => [] },
  playlists: { type: Array, default: () => [] },
  currentTrack: { type: Object, default: null },
  eyebrow: { type: String, default: 'Your library' },
  heading: { type: String, default: 'All your music' },
  emptyText: { type: String, default: 'No tracks yet. Add an artist from the sidebar.' },
  showActions: { type: Boolean, default: false },
  shuffle: { type: Boolean, default: false },
})

const emit = defineEmits([
  'select-track',
  'play-all',
  'shuffle-all',
  'add-to-playlist',
  'new-playlist',
])

function isCurrent(track) {
  return track.id === props.currentTrack?.id
}
</script>

<template>
  <section>
    <header class="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">{{ eyebrow }}</p>
        <h1 class="mt-2 text-3xl font-bold tracking-tight">{{ heading }}</h1>
      </div>
      <div class="flex items-center gap-3">
        <button
          v-if="showActions"
          type="button"
          class="inline-flex items-center gap-2 rounded-md bg-accent px-4 py-2 text-sm font-semibold text-black transition hover:bg-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-canvas disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="!tracks.length"
          aria-label="Play all"
          @click="emit('play-all')"
        >
          <svg viewBox="0 0 24 24" class="h-4 w-4" fill="currentColor" aria-hidden="true">
            <path d="M8 5v14l11-7z" />
          </svg>
          Play
        </button>
        <button
          v-if="showActions"
          type="button"
          :aria-pressed="shuffle"
          class="inline-flex items-center gap-2 rounded-md border border-white/10 px-4 py-2 text-sm font-medium text-white transition hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-canvas disabled:cursor-not-allowed disabled:opacity-50"
          :class="shuffle ? 'text-accent' : ''"
          :disabled="!tracks.length"
          aria-label="Shuffle all"
          @click="emit('shuffle-all')"
        >
          <svg viewBox="0 0 24 24" class="h-4 w-4" fill="currentColor" aria-hidden="true">
            <path d="M10.59 9.17 5.41 4 4 5.41l5.17 5.17 1.42-1.41zM14.5 4l2.04 2.04L4 18.59 5.41 20 17.96 7.46 20 9.5V4h-5.5zm.33 9.41-1.41 1.41 3.13 3.13L14.5 20H20v-5.5l-2.04 2.04-3.13-3.13z" />
          </svg>
          Shuffle
        </button>
        <span class="rounded-full border border-white/10 px-3 py-1 text-xs text-muted">
          {{ tracks.length }} track{{ tracks.length === 1 ? '' : 's' }}
        </span>
      </div>
    </header>

    <p v-if="!tracks.length" class="text-sm text-muted">{{ emptyText }}</p>

    <ul v-else class="space-y-1">
      <li v-for="(track, index) in tracks" :key="track.id">
        <div
          class="flex items-center gap-2 rounded-md pr-1 transition hover:bg-white/10"
          :class="isCurrent(track) ? 'bg-white/5' : ''"
        >
          <button
            type="button"
            class="flex min-w-0 flex-1 items-center gap-4 py-2 pl-3 text-left text-sm"
            :aria-current="isCurrent(track) ? 'true' : undefined"
            @click="emit('select-track', track)"
          >
            <span
              v-if="isCurrent(track)"
              class="w-6 shrink-0 text-right text-xs text-accent"
              title="Now playing"
              aria-hidden="true"
            >♪</span>
            <span
              v-else
              class="w-6 shrink-0 text-right text-xs tabular-nums text-muted"
            >{{ index + 1 }}</span>
            <span class="min-w-0 flex-1">
              <span class="block truncate font-medium">{{ track.title }}</span>
              <span class="block truncate text-xs text-muted sm:hidden">{{ track.artist }}</span>
            </span>
            <span class="hidden w-1/4 min-w-0 truncate text-muted sm:block">{{ track.artist }}</span>
            <span class="hidden w-1/4 min-w-0 truncate text-muted md:block">{{ track.album }}</span>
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
    </ul>
  </section>
</template>
