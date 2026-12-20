<script setup>
import { computed, ref, watch } from 'vue'
import FavoriteButton from './FavoriteButton.vue'
import Icon from './Icon.vue'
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
const editing = ref(false)

watch(
  () => props.playlist?.id,
  () => {
    editing.value = false
  },
)

function isCurrent(track) {
  return track.id === props.currentTrack?.id
}
</script>

<template>
  <section>
    <header class="flex flex-wrap items-end justify-between gap-4 py-6 sm:py-8">
      <div class="min-w-0">
        <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">Playlist</p>
        <div class="mt-3 flex min-w-0 items-center gap-3">
          <h1 class="font-display text-3xl font-bold tracking-tight break-words line-clamp-2">{{ playlist.name }}</h1>
          <button
            type="button"
            class="hit-target inline-flex shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-ring"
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

      <div class="flex flex-wrap items-center gap-3">
        <button
          type="button"
          class="hit-target inline-flex items-center gap-2 rounded-md bg-accent px-4 py-2 text-sm font-semibold text-black transition hover:bg-accent-hover focus-ring disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="!tracks.length"
          aria-label="Play playlist"
          @click="emit('play-playlist')"
        >
          <Icon name="play" class="h-4 w-4" />
          Play
        </button>
        <button
          type="button"
          :aria-pressed="shuffle"
          class="hit-target inline-flex items-center gap-2 rounded-md border border-white/10 px-4 py-2 text-sm font-medium text-white transition hover:bg-white/10 focus-ring disabled:cursor-not-allowed disabled:opacity-50"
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
        <button
          type="button"
          class="hit-target inline-flex items-center gap-2 rounded-md border border-white/10 px-4 py-2 text-sm font-medium text-white transition hover:bg-white/10 focus-ring sm:hidden"
          :aria-pressed="editing"
          :aria-label="editing ? 'Done editing playlist' : 'Edit playlist'"
          @click="editing = !editing"
        >
          {{ editing ? 'Done' : 'Edit' }}
        </button>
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
          class="flex flex-wrap items-center gap-2 rounded-md pr-1 transition hover:bg-white/10 sm:flex-nowrap"
          :class="isCurrent(track) ? 'bg-white/5' : ''"
        >
          <button
            type="button"
            class="order-1 flex min-w-0 flex-1 items-center gap-4 py-2.5 pl-3 text-left text-sm focus-ring"
            :aria-current="isCurrent(track) ? 'true' : undefined"
            @click="emit('select-track', track)"
          >
            <span
              v-if="isCurrent(track)"
              class="flex w-6 shrink-0 items-center justify-end text-accent"
              title="Now playing"
              aria-hidden="true"
            >
              <Icon name="note" class="h-4 w-4" />
            </span>
            <span v-else class="w-6 shrink-0 text-right text-xs tabular-nums text-muted">
              {{ index + 1 }}
            </span>
            <span class="min-w-0 flex-1">
              <span class="line-clamp-2 break-words font-medium">{{ track.title }}</span>
              <span class="block truncate text-xs text-muted sm:hidden">{{ track.artist }}</span>
            </span>
            <span class="hidden w-1/4 min-w-0 truncate text-muted sm:block">{{ track.artist }}</span>
            <span class="hidden w-1/4 min-w-0 truncate text-muted md:block">{{ track.album }}</span>
            <span class="w-12 shrink-0 text-right text-xs tabular-nums text-muted">
              {{ formatTime(track.duration) }}
            </span>
          </button>

          <div
            class="order-3 w-full items-center justify-end gap-2 border-t border-white/5 pb-1 pl-3 pt-1 sm:order-2 sm:flex sm:w-auto sm:justify-start sm:border-0 sm:p-0"
            :class="editing ? 'flex' : 'hidden'"
          >
            <button
              type="button"
              :disabled="index === 0"
              :aria-label="`Move ${track.title} up`"
              title="Move up"
              class="hit-target inline-flex shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-ring disabled:cursor-not-allowed disabled:opacity-20 disabled:hover:bg-transparent disabled:hover:text-muted"
              @click="emit('move-track', index, -1)"
            >
              <Icon name="chevron-up" class="h-4 w-4" />
            </button>
            <button
              type="button"
              :disabled="index === tracks.length - 1"
              :aria-label="`Move ${track.title} down`"
              title="Move down"
              class="hit-target inline-flex shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-ring disabled:cursor-not-allowed disabled:opacity-20 disabled:hover:bg-transparent disabled:hover:text-muted"
              @click="emit('move-track', index, 1)"
            >
              <Icon name="chevron-down" class="h-4 w-4" />
            </button>
            <button
              type="button"
              :aria-label="`Remove ${track.title} from playlist`"
              title="Remove from playlist"
              class="hit-target inline-flex shrink-0 items-center justify-center rounded-full text-muted transition hover:bg-white/10 hover:text-white focus-ring"
              @click="emit('remove-track', track)"
            >
              <Icon name="close" class="h-4 w-4" />
            </button>
          </div>
          <FavoriteButton :track="track" class="order-2 sm:order-3" />
        </div>
      </li>
    </ol>
  </section>
</template>
