<script setup>
import { computed } from 'vue'
import FavoriteButton from './FavoriteButton.vue'
import { formatTime } from '../format.js'

const props = defineProps({
  playlist: {
    type: Object,
    default: () => ({ id: null, name: '', tracks: [] }),
  },
  currentTrack: { type: Object, default: null },
  shuffle: { type: Boolean, default: false },
})

const emit = defineEmits([
  'select-track',
  'play-playlist',
  'shuffle-playlist',
  'rename',
  'remove-track',
  'move-track',
])

const tracks = computed(() => props.playlist?.tracks ?? [])

function isCurrent(track) {
  return track.id === props.currentTrack?.id
}
</script>

<template>
  <section>
    <header class="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div class="min-w-0">
        <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">Playlist</p>
        <div class="mt-2 flex min-w-0 items-center gap-3">
          <h1 class="truncate text-3xl font-bold tracking-tight">{{ playlist.name }}</h1>
          <button
            type="button"
            class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
            aria-label="Rename playlist"
            title="Rename playlist"
            @click="emit('rename')"
          >
            <svg viewBox="0 0 24 24" class="h-4 w-4" fill="currentColor" aria-hidden="true">
              <path d="M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z" />
            </svg>
          </button>
        </div>
      </div>

      <div class="flex items-center gap-3">
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-md bg-accent px-4 py-2 text-sm font-semibold text-black transition hover:bg-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-canvas disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="!tracks.length"
          aria-label="Play playlist"
          @click="emit('play-playlist')"
        >
          <svg viewBox="0 0 24 24" class="h-4 w-4" fill="currentColor" aria-hidden="true">
            <path d="M8 5v14l11-7z" />
          </svg>
          Play
        </button>
        <button
          type="button"
          :aria-pressed="shuffle"
          class="inline-flex items-center gap-2 rounded-md border border-white/10 px-4 py-2 text-sm font-medium text-white transition hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-canvas disabled:cursor-not-allowed disabled:opacity-50"
          :class="shuffle ? 'text-accent' : ''"
          :disabled="!tracks.length"
          aria-label="Shuffle playlist"
          @click="emit('shuffle-playlist')"
        >
          <svg viewBox="0 0 24 24" class="h-4 w-4" fill="currentColor" aria-hidden="true">
            <path d="M10.59 9.17 5.41 4 4 5.41l5.17 5.17 1.42-1.41zM14.5 4l2.04 2.04L4 18.59 5.41 20 17.96 7.46 20 9.5V4h-5.5zm.33 9.41-1.41 1.41 3.13 3.13L14.5 20H20v-5.5l-2.04 2.04-3.13-3.13z" />
          </svg>
          Shuffle
        </button>
        <span class="rounded-full border border-white/10 px-3 py-1 text-xs tabular-nums text-muted">
          {{ tracks.length }} track{{ tracks.length === 1 ? '' : 's' }}
        </span>
      </div>
    </header>

    <div
      v-if="!tracks.length"
      class="rounded-lg border border-white/10 bg-panel/60 p-6 text-sm text-muted"
    >
      This playlist is empty. Use the add-to-playlist button on any track to build it.
    </div>

    <ol v-else class="space-y-1">
      <li v-for="(track, index) in tracks" :key="track.id">
        <div
          class="group flex items-center gap-1 rounded-md pr-1 transition hover:bg-white/10"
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
              class="flex w-6 shrink-0 justify-end text-accent"
              title="Now playing"
              aria-hidden="true"
            >
              <svg viewBox="0 0 24 24" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <path d="M9 18V5l12-2v13" />
                <circle cx="6" cy="18" r="3" />
                <circle cx="18" cy="16" r="3" />
              </svg>
            </span>
            <span v-else class="w-6 shrink-0 text-right text-xs tabular-nums text-muted">
              {{ index + 1 }}
            </span>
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

          <button
            type="button"
            :disabled="index === 0"
            :aria-label="`Move ${track.title} up`"
            title="Move up"
            class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-20 disabled:hover:bg-transparent disabled:hover:text-muted"
            @click="emit('move-track', index, -1)"
          >
            <svg viewBox="0 0 24 24" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M6 15l6-6 6 6" />
            </svg>
          </button>
          <button
            type="button"
            :disabled="index === tracks.length - 1"
            :aria-label="`Move ${track.title} down`"
            title="Move down"
            class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-20 disabled:hover:bg-transparent disabled:hover:text-muted"
            @click="emit('move-track', index, 1)"
          >
            <svg viewBox="0 0 24 24" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M6 9l6 6 6-6" />
            </svg>
          </button>
          <button
            type="button"
            :aria-label="`Remove ${track.title} from playlist`"
            title="Remove from playlist"
            class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-muted transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
            @click="emit('remove-track', track)"
          >
            <svg viewBox="0 0 24 24" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
          <FavoriteButton :track="track" />
        </div>
      </li>
    </ol>
  </section>
</template>
