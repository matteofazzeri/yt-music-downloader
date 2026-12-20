<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import Icon from './Icon.vue'
import { formatTime } from '../format.js'

const props = defineProps({
  preview: { type: Object, required: true },
  busy: { type: Boolean, default: false },
  error: { type: String, default: '' },
  libraryTracks: { type: Array, default: () => [] },
  currentTrack: { type: Object, default: null },
})

const emit = defineEmits(['close', 'download'])

const selected = ref({})
const expanded = ref({})
const closeButton = ref(null)

const releases = computed(() => props.preview.releases ?? [])
const totalTracks = computed(() =>
  releases.value.reduce((sum, release) => sum + release.tracks.length, 0),
)
const libraryKeys = computed(() => {
  const keys = new Set()
  for (const track of props.libraryTracks) {
    keys.add(`${normalize(track.artist)}|${normalize(track.title)}`)
  }
  return keys
})
const selectedTracks = computed(() => {
  const tracks = []

  for (const release of releases.value) {
    release.tracks.forEach((track, index) => {
      if (!selected.value[trackKey(release, index)] || isDownloaded(track)) return

      tracks.push({
        title: track.title,
        album: release.title,
        artist: props.preview.artist,
      })
    })
  }

  return tracks
})

function normalize(value) {
  return (value || '').trim().toLowerCase()
}

function isDownloaded(track) {
  if (track.is_downloaded) return true
  return libraryKeys.value.has(`${normalize(props.preview.artist)}|${normalize(track.title)}`)
}

function isPlaying(release, track) {
  const current = props.currentTrack
  if (!current) return false

  const album = normalize(current.album)
  return (
    normalize(current.artist) === normalize(props.preview.artist) &&
    normalize(current.title) === normalize(track.title) &&
    (album === normalize(release.title) || album === 'singles')
  )
}

function selectableTracks(release) {
  return release.tracks.filter((track) => !isDownloaded(track))
}

function trackKey(release, index) {
  return `${release.id}:${index}`
}

function selectedCount(release) {
  return release.tracks.reduce(
    (count, track, index) =>
      count + (!isDownloaded(track) && selected.value[trackKey(release, index)] ? 1 : 0),
    0,
  )
}

function isReleaseSelected(release) {
  const selectable = selectableTracks(release)
  return selectable.length > 0 && selectedCount(release) === selectable.length
}

function isReleasePartial(release) {
  const count = selectedCount(release)
  return count > 0 && count < selectableTracks(release).length
}

function isReleaseDownloaded(release) {
  return release.tracks.length > 0 && selectableTracks(release).length === 0
}

function toggleTrack(release, index) {
  if (isDownloaded(release.tracks[index])) return

  const key = trackKey(release, index)
  selected.value = { ...selected.value, [key]: !selected.value[key] }
}

function toggleRelease(release) {
  if (!selectableTracks(release).length) return

  const select = !isReleaseSelected(release)
  const next = { ...selected.value }

  release.tracks.forEach((track, index) => {
    if (isDownloaded(track)) return

    const key = trackKey(release, index)
    if (select) next[key] = true
    else delete next[key]
  })

  selected.value = next
}

function toggleExpanded(release) {
  expanded.value = {
    ...expanded.value,
    [release.id]: !expanded.value[release.id],
  }
}

function close() {
  if (!props.busy) emit('close')
}

function onKeydown(event) {
  if (event.key === 'Escape') close()
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  nextTick(() => closeButton.value?.focus())
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <Teleport to="body">
    <div
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
      @click.self="close"
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="preview-title"
        class="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-white/10 bg-panel shadow-2xl"
      >
        <header class="flex items-start justify-between gap-4 border-b border-white/10 px-5 py-4">
          <div class="min-w-0">
            <p class="text-xs font-semibold uppercase tracking-[0.3em] text-muted">Preview</p>
            <h2 id="preview-title" class="mt-1 truncate font-display text-2xl font-bold">
              {{ preview.artist }}
            </h2>
            <p class="mt-1 text-sm text-muted tabular-nums">
              {{ releases.length }} releases · {{ totalTracks }} tracks
            </p>
          </div>
          <button
            ref="closeButton"
            type="button"
            aria-label="Close preview"
            :disabled="busy"
            class="hit-target inline-flex shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-ring disabled:opacity-40"
            @click="close"
          >
            <Icon name="close" class="h-5 w-5" />
          </button>
        </header>

        <div class="min-h-0 flex-1 overflow-y-auto px-5 py-4">
          <p
            v-if="error"
            class="mb-4 rounded-md bg-red-500/10 px-3 py-2 text-sm text-red-300"
          >
            {{ error }}
          </p>

          <p v-if="!releases.length" class="text-sm text-muted">No releases found.</p>

          <ul v-else class="space-y-2">
            <li
              v-for="release in releases"
              :key="release.id"
              class="overflow-hidden rounded-lg border border-white/5 bg-black/20"
            >
              <div class="flex items-center gap-3 px-3 py-2.5">
                <input
                  type="checkbox"
                  class="h-4 w-4 shrink-0 accent-accent focus-ring"
                  :checked="isReleaseSelected(release)"
                  :indeterminate.prop="isReleasePartial(release)"
                  :disabled="isReleaseDownloaded(release)"
                  :aria-label="`Select all tracks from ${release.title}`"
                  :title="isReleaseDownloaded(release) ? 'All tracks already downloaded' : ''"
                  @change="toggleRelease(release)"
                />

                <button
                  type="button"
                  class="hit-target flex min-w-0 flex-1 items-center gap-3 text-left focus-ring"
                  :aria-expanded="!!expanded[release.id]"
                  @click="toggleExpanded(release)"
                >
                  <span class="min-w-0 flex-1">
                    <span class="block truncate text-sm font-medium">
                      {{ release.title }}
                      <span
                        v-if="isReleaseDownloaded(release)"
                        class="ml-1 inline-flex align-middle text-accent"
                        title="All tracks downloaded"
                        role="img"
                        aria-label="All tracks downloaded"
                      >
                        <Icon name="check" class="h-4 w-4" />
                      </span>
                    </span>
                    <span class="block truncate text-xs text-muted">
                      {{ release.type }}
                      <template v-if="release.year"> · {{ release.year }}</template>
                      · {{ release.tracks.length }} tracks
                    </span>
                  </span>
                  <span class="text-xs tabular-nums text-muted">
                    {{ selectedCount(release) }}/{{ release.tracks.length }}
                  </span>
                  <span
                    :class="[
                      'inline-flex text-muted transition',
                      expanded[release.id] ? 'rotate-180' : '',
                    ]"
                    aria-hidden="true"
                  >
                    <Icon name="chevron-down" class="h-4 w-4" />
                  </span>
                </button>
              </div>

              <ul v-if="expanded[release.id]" class="border-t border-white/5 px-3 py-1">
                <li v-for="(track, index) in release.tracks" :key="`${release.id}-${index}`">
                  <label
                    class="flex items-center gap-3 rounded-md px-2 py-1.5 text-sm transition"
                    :class="[
                      isPlaying(release, track) ? 'bg-white/5' : '',
                      isDownloaded(track)
                        ? 'cursor-default text-muted'
                        : 'cursor-pointer hover:bg-white/5',
                    ]"
                  >
                    <input
                      type="checkbox"
                      class="h-4 w-4 shrink-0 accent-accent focus-ring"
                      :checked="!!selected[trackKey(release, index)]"
                      :disabled="isDownloaded(track)"
                      @change="toggleTrack(release, index)"
                    />
                    <span class="min-w-0 flex-1 truncate">
                      <span
                        v-if="isPlaying(release, track)"
                        class="mr-1 inline-flex align-middle text-accent"
                        title="Now playing"
                        role="img"
                        aria-label="Now playing"
                      >
                        <Icon name="note" class="h-4 w-4" />
                      </span>
                      {{ track.title }}
                    </span>
                    <span
                      v-if="isDownloaded(track)"
                      class="inline-flex shrink-0 align-middle text-xs font-semibold text-accent"
                      title="Already downloaded"
                      role="img"
                      aria-label="Already downloaded"
                    >
                      <Icon name="check" class="h-4 w-4" />
                    </span>
                    <span class="text-xs tabular-nums text-muted">
                      {{ formatTime(track.duration) }}
                    </span>
                  </label>
                </li>
              </ul>
            </li>
          </ul>
        </div>

        <footer
          class="flex flex-wrap items-center justify-between gap-3 border-t border-white/10 px-5 py-4"
        >
          <p class="text-sm text-muted">
            {{ selectedTracks.length }}
            {{ selectedTracks.length === 1 ? 'track' : 'tracks' }} selected
          </p>

          <div class="flex items-center gap-2">
            <button
              type="button"
              :disabled="busy"
              class="hit-target inline-flex items-center justify-center rounded-md px-3 py-2 text-sm text-muted transition hover:text-white focus-ring disabled:opacity-40"
              @click="close"
            >
              Cancel
            </button>
            <button
              type="button"
              :disabled="!selectedTracks.length || busy"
              class="hit-target inline-flex items-center justify-center rounded-md bg-accent px-4 py-2 text-sm font-semibold text-black transition hover:bg-accent-hover focus-ring disabled:cursor-not-allowed disabled:opacity-50"
              @click="emit('download', selectedTracks)"
            >
              {{ busy ? 'Starting…' : 'Download selected' }}
            </button>
          </div>
        </footer>
      </section>
    </div>
  </Teleport>
</template>
