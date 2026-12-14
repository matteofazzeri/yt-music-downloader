<script setup>
import { computed } from 'vue'
import { formatTime } from '../format.js'

const props = defineProps({
  artist: { type: String, default: '' },
  album: { type: String, default: '' },
  tracks: { type: Array, default: () => [] },
  currentTrack: { type: Object, default: null },
})

const emit = defineEmits(['back', 'select-track'])

function isCurrent(track) {
  return track.id === props.currentTrack?.id
}

const cover = computed(() => props.tracks.find((track) => track.cover)?.cover ?? null)
const year = computed(() => props.tracks.find((track) => track.year)?.year ?? null)
const totalDuration = computed(() =>
  props.tracks.reduce((sum, track) => sum + (track.duration || 0), 0),
)

const meta = computed(() => {
  const parts = [props.artist]
  if (year.value) parts.push(year.value)
  parts.push(`${props.tracks.length} tracks`)
  parts.push(formatTotal(totalDuration.value))
  return parts.join(' · ')
})

function formatTotal(seconds) {
  const minutes = Math.round(seconds / 60)
  if (!minutes) return '0 min'
  if (minutes < 60) return `${minutes} min`

  return `${Math.floor(minutes / 60)} hr ${minutes % 60} min`
}
</script>

<template>
  <section>
    <button
      type="button"
      class="mb-6 inline-flex items-center gap-2 text-sm text-muted transition hover:text-white"
      @click="emit('back')"
    >
      <span aria-hidden="true">←</span> {{ artist }}
    </button>

    <header class="mb-8 flex flex-col gap-6 sm:flex-row sm:items-end">
      <div class="h-48 w-48 shrink-0 overflow-hidden rounded-lg bg-gradient-to-br from-zinc-700 to-black shadow-xl">
        <img v-if="cover" :src="cover" :alt="`${album} cover`" class="h-full w-full object-cover" />
        <span v-else class="flex h-full items-center justify-center text-5xl text-white/20" aria-hidden="true">♪</span>
      </div>

      <div class="min-w-0">
        <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">Album</p>
        <h1 class="mt-2 text-4xl font-black tracking-tight">{{ album }}</h1>
        <p class="mt-3 text-sm text-muted">{{ meta }}</p>
      </div>
    </header>

    <ol class="space-y-1">
      <li v-for="(track, index) in tracks" :key="track.id">
        <button
          type="button"
          class="group flex w-full items-center gap-4 rounded-md px-3 py-2 text-left text-sm transition hover:bg-white/10"
          :class="isCurrent(track) ? 'bg-white/5' : ''"
          :aria-current="isCurrent(track) ? 'true' : undefined"
          @click="emit('select-track', track)"
        >
          <span
            v-if="isCurrent(track)"
            class="w-6 shrink-0 text-right text-xs text-accent group-hover:hidden"
            title="Now playing"
            aria-hidden="true"
          >♪</span>
          <span
            v-else
            class="w-6 shrink-0 text-right text-xs tabular-nums text-muted group-hover:hidden"
          >{{ track.track || index + 1 }}</span>
          <span class="hidden w-6 shrink-0 text-accent group-hover:inline" aria-hidden="true">▶</span>
          <span class="min-w-0 flex-1">
            <span class="block truncate font-medium">
              {{ track.title }}
              <span class="text-accent" title="Downloaded" aria-label="Downloaded">✓</span>
            </span>
            <span class="block truncate text-xs text-muted sm:hidden">{{ artist }}</span>
          </span>
          <span class="w-12 shrink-0 text-right text-xs tabular-nums text-muted">
            {{ formatTime(track.duration) }}
          </span>
        </button>
      </li>
    </ol>
  </section>
</template>
