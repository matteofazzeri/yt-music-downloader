<script setup>
import { computed } from 'vue'
import AddToPlaylistButton from './AddToPlaylistButton.vue'
import FavoriteButton from './FavoriteButton.vue'
import Icon from './Icon.vue'
import { formatTime } from '../format.js'

const props = defineProps({
  query: { type: String, default: '' },
  results: {
    type: Object,
    default: () => ({ artists: [], albums: [], tracks: [] }),
  },
  playlists: { type: Array, default: () => [] },
  currentTrack: { type: Object, default: null },
})

const emit = defineEmits([
  'select-artist',
  'select-album',
  'select-track',
  'add-to-playlist',
  'new-playlist',
])

function isCurrent(track) {
  return track.id === props.currentTrack?.id
}

const total = computed(
  () => props.results.artists.length + props.results.albums.length + props.results.tracks.length,
)

function onCoverError(event, item) {
  const src = event.target.getAttribute('src')

  if (item.cover && src !== item.cover) {
    event.target.src = item.cover
  } else {
    event.target.style.display = 'none'
  }
}
</script>

<template>
  <section>
    <header class="flex flex-wrap items-end justify-between gap-4 py-6 sm:py-8">
      <div>
        <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">Search</p>
        <h1 class="mt-3 font-display text-3xl font-bold tracking-tight break-words line-clamp-2">Results for “{{ query }}”</h1>
      </div>
      <span class="rounded-full border border-white/10 px-3 py-1 text-xs tabular-nums text-muted">
        {{ total }} results
      </span>
    </header>

    <p v-if="!total" class="text-sm text-muted">No results for “{{ query }}”.</p>

    <div v-else class="space-y-10">
      <section v-if="results.artists.length">
      <h2 class="mb-4 text-lg font-semibold">Artists</h2>
        <div class="grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-5">
          <button
            v-for="name in results.artists"
            :key="name"
            type="button"
            class="group flex items-center gap-3 rounded-xl border border-white/10 bg-panel p-4 text-left transition hover:border-white/20 focus-ring"
            @click="emit('select-artist', name)"
          >
            <span
              class="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-emerald-700 to-zinc-900"
              aria-hidden="true"
            >
              <Icon name="note" class="h-5 w-5" />
            </span>
            <span class="min-w-0">
              <span class="block truncate font-semibold">{{ name }}</span>
              <span class="block truncate text-xs text-muted">Artist</span>
            </span>
          </button>
        </div>
      </section>

      <section v-if="results.albums.length">
        <h2 class="mb-4 text-lg font-semibold">Albums</h2>
        <div class="grid grid-cols-2 gap-4 md:grid-cols-4 lg:grid-cols-5">
          <button
            v-for="item in results.albums"
            :key="`${item.artist}|${item.album}`"
            type="button"
            class="group rounded-xl border border-white/10 bg-panel p-5 text-left transition hover:border-white/20 focus-ring"
            @click="emit('select-album', item.artist, item.album)"
          >
            <span class="card-cover relative mb-4 block">
              <span class="relative block aspect-square overflow-hidden rounded-lg bg-gradient-to-br from-zinc-700 to-black">
                <span class="absolute inset-0 flex items-center justify-center text-white/20" aria-hidden="true">
                  <Icon name="note" class="h-9 w-9" />
                </span>
                <img
                  v-if="item.cover_url || item.cover"
                  :src="item.cover_url || item.cover"
                  :alt="`${item.album} cover`"
                  class="cover-zoom relative h-full w-full object-cover"
                  @error="onCoverError($event, item)"
                />
              </span>
            </span>
            <span class="block line-clamp-2 break-words font-semibold">{{ item.album }}</span>
            <span class="block truncate text-xs text-muted">{{ item.artist }} · {{ item.count }} tracks</span>
          </button>
        </div>
      </section>

      <section v-if="results.tracks.length">
        <h2 class="mb-4 text-lg font-semibold">Songs</h2>
        <ul class="space-y-1">
          <li v-for="track in results.tracks" :key="track.id">
            <div
              class="flex items-center gap-2 rounded-md pr-1 transition hover:bg-white/10"
              :class="isCurrent(track) ? 'bg-white/5' : ''"
            >
              <button
                type="button"
                class="hit-target flex min-w-0 flex-1 items-center gap-4 py-2.5 pl-3 text-left text-sm focus-ring"
                :aria-current="isCurrent(track) ? 'true' : undefined"
                @click="emit('select-track', track)"
              >
                <span class="min-w-0 flex-1">
                  <span class="flex items-start gap-1 font-medium">
                    <span
                      v-if="isCurrent(track)"
                      class="mt-1 inline-flex shrink-0 text-accent"
                      title="Now playing"
                      aria-hidden="true"
                    >
                      <Icon name="note" class="h-4 w-4" />
                    </span>
                    <span class="line-clamp-2 break-words">{{ track.title }}</span>
                  </span>
                  <span class="block truncate text-xs text-muted">{{ track.artist }} · {{ track.album }}</span>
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
        </ul>
      </section>
    </div>
  </section>
</template>
