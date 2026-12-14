<script setup>
import { formatTime } from '../format.js'

const props = defineProps({
  tracks: { type: Array, default: () => [] },
  currentTrack: { type: Object, default: null },
})

const emit = defineEmits(['select-track'])

function isCurrent(track) {
  return track.id === props.currentTrack?.id
}
</script>

<template>
  <section>
    <header class="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">Your library</p>
        <h1 class="mt-2 text-3xl font-bold tracking-tight">All your music</h1>
      </div>
      <span class="rounded-full border border-white/10 px-3 py-1 text-xs text-muted">
        {{ tracks.length }} tracks
      </span>
    </header>

    <p v-if="!tracks.length" class="text-sm text-muted">
      No tracks yet. Add an artist from the sidebar.
    </p>

    <ul v-else class="space-y-1">
      <li v-for="(track, index) in tracks" :key="track.id">
        <button
          type="button"
          class="flex w-full items-center gap-4 rounded-md px-3 py-2 text-left text-sm transition hover:bg-white/10"
          :class="isCurrent(track) ? 'bg-white/5' : ''"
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
            <span class="block truncate font-medium">
              {{ track.title }}
              <span class="text-accent" title="Downloaded" aria-label="Downloaded">✓</span>
            </span>
            <span class="block truncate text-xs text-muted sm:hidden">{{ track.artist }}</span>
          </span>
          <span class="hidden w-1/4 min-w-0 truncate text-muted sm:block">{{ track.artist }}</span>
          <span class="hidden w-1/4 min-w-0 truncate text-muted md:block">{{ track.album }}</span>
          <span class="w-12 shrink-0 text-right text-xs tabular-nums text-muted">
            {{ formatTime(track.duration) }}
          </span>
        </button>
      </li>
    </ul>
  </section>
</template>
