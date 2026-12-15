<script setup>
import { computed } from 'vue'

const props = defineProps({
  artists: { type: Object, default: () => ({}) },
  artist: { type: String, default: null },
  currentTrack: { type: Object, default: null },
})

const emit = defineEmits(['back', 'select-artist', 'select-album', 'play-artist', 'play-album'])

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
    <header class="mb-6">
      <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">Browse</p>
      <div class="mt-2 flex flex-wrap items-end justify-between gap-4">
        <h1 class="text-3xl font-bold tracking-tight">Artists</h1>
        <span class="rounded-full border border-white/10 px-3 py-1 text-xs text-muted">
          {{ pluralize(artistNames.length, 'artist', 'artists') }}
        </span>
      </div>
    </header>

    <p v-if="!artistNames.length" class="text-sm text-muted">
      No artists yet. Add one from the sidebar.
    </p>

    <div v-else class="grid grid-cols-2 gap-4 md:grid-cols-4 lg:grid-cols-5">
      <article
        v-for="name in artistNames"
        :key="name"
        class="group relative rounded-xl bg-panel p-4 transition hover:bg-white/10"
        :class="isCurrentArtist(name) ? 'ring-1 ring-accent/60' : ''"
      >
        <button
          type="button"
          class="absolute inset-0 z-10 rounded-xl focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
          :aria-label="`Open ${name}`"
          @click="emit('select-artist', name)"
        />

        <div class="relative mb-4">
          <div class="relative aspect-square overflow-hidden rounded-full bg-gradient-to-br" :class="gradient(name)">
            <span class="absolute inset-0 flex items-center justify-center text-5xl text-white/20" aria-hidden="true">
              ♪
            </span>
          </div>
          <button
            type="button"
            :aria-label="`Play ${name}`"
            class="absolute bottom-2 right-2 z-20 flex h-10 w-10 translate-y-2 items-center justify-center rounded-full bg-accent text-sm text-black opacity-0 shadow-lg transition hover:scale-105 hover:bg-accent-hover focus-visible:translate-y-0 focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/70 group-hover:translate-y-0 group-hover:opacity-100 pointer-events-none group-hover:pointer-events-auto"
            @click="emit('play-artist', name)"
          >
            ▶
          </button>
        </div>

        <div class="flex items-center gap-2">
          <h3 class="min-w-0 truncate font-semibold">{{ name }}</h3>
          <span
            v-if="isCurrentArtist(name)"
            class="shrink-0 text-xs text-accent"
            title="Now playing"
            role="img"
            aria-label="Now playing"
          >♪</span>
        </div>
        <p class="text-sm text-muted flex flex-col gap-0.5">
          <span>{{ artistSummary(name).albums }}</span>
          <span>{{ artistSummary(name).tracks }}</span>
        </p>
      </article>
    </div>
  </section>

  <section v-else>
    <button
      type="button"
      class="mb-6 inline-flex items-center gap-2 text-sm text-muted transition hover:text-white"
      @click="emit('back')"
    >
      <span aria-hidden="true">←</span> All artists
    </button>

    <header class="mb-6">
      <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">Artist</p>
      <div class="mt-2 flex flex-wrap items-end justify-between gap-4">
        <h1 class="truncate text-3xl font-bold tracking-tight">{{ artist }}</h1>
        <span class="rounded-full border border-white/10 px-3 py-1 text-xs text-muted">
          {{ pluralize(albumCards.length, 'album', 'albums') }}
        </span>
      </div>
    </header>

    <p v-if="!albumCards.length" class="text-sm text-muted">No albums for this artist.</p>

    <div v-else class="grid grid-cols-2 gap-4 md:grid-cols-4 lg:grid-cols-5">
      <article
        v-for="card in albumCards"
        :key="card.name"
        class="group relative rounded-xl bg-panel p-4 transition hover:bg-white/10"
        :class="isCurrentAlbum(card) ? 'ring-1 ring-accent/60' : ''"
      >
        <button
          type="button"
          class="absolute inset-0 z-10 rounded-xl focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
          :aria-label="`Open ${card.name}`"
          @click="emit('select-album', card.name)"
        />

        <div class="relative mb-4 aspect-square overflow-hidden rounded-lg bg-gradient-to-br" :class="gradient(card.name)">
          <span class="absolute inset-0 flex items-center justify-center text-5xl text-white/20" aria-hidden="true">
            ♪
          </span>
          <img
            v-if="card.cover_url || card.cover"
            :key="card.cover_url || card.cover"
            :src="card.cover_url || card.cover"
            :alt="`${card.name} cover`"
            class="relative h-full w-full object-cover"
            @error="onCoverError($event, card)"
          />
          <button
            type="button"
            :aria-label="`Play ${card.name}`"
            class="absolute bottom-2 right-2 z-20 flex h-10 w-10 translate-y-2 items-center justify-center rounded-full bg-accent text-sm text-black opacity-0 shadow-lg transition hover:scale-105 hover:bg-accent-hover focus-visible:translate-y-0 focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/70 group-hover:translate-y-0 group-hover:opacity-100 pointer-events-none group-hover:pointer-events-auto"
            @click="emit('play-album', card.name)"
          >
            ▶
          </button>
        </div>

        <div class="flex items-center gap-2">
          <h3 class="min-w-0 truncate font-semibold">{{ card.name }}</h3>
          <span
            v-if="isCurrentAlbum(card)"
            class="shrink-0 text-xs text-accent"
            title="Now playing"
            role="img"
            aria-label="Now playing"
          >♪</span>
        </div>
        <p class="text-sm text-muted">{{ pluralize(card.count, 'track', 'tracks') }}</p>
      </article>
    </div>
  </section>
</template>
