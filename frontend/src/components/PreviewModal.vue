<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { formatTime } from '../format.js'

const props = defineProps({
  preview: { type: Object, required: true },
  busy: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['close', 'download'])

const selected = ref({})
const expanded = ref({})
const closeButton = ref(null)

const releases = computed(() => props.preview.releases ?? [])
const totalTracks = computed(() =>
  releases.value.reduce((sum, release) => sum + release.tracks.length, 0),
)
const selectedTracks = computed(() => {
  const tracks = []

  for (const release of releases.value) {
    release.tracks.forEach((track, index) => {
      if (!selected.value[trackKey(release, index)]) return

      tracks.push({
        title: track.title,
        album: release.title,
        artist: props.preview.artist,
      })
    })
  }

  return tracks
})

function trackKey(release, index) {
  return `${release.id}:${index}`
}

function selectedCount(release) {
  return release.tracks.reduce(
    (count, _, index) => count + (selected.value[trackKey(release, index)] ? 1 : 0),
    0,
  )
}

function isReleaseSelected(release) {
  return release.tracks.length > 0 && selectedCount(release) === release.tracks.length
}

function isReleasePartial(release) {
  const count = selectedCount(release)
  return count > 0 && count < release.tracks.length
}

function toggleTrack(release, index) {
  const key = trackKey(release, index)
  selected.value = { ...selected.value, [key]: !selected.value[key] }
}

function toggleRelease(release) {
  const select = !isReleaseSelected(release)
  const next = { ...selected.value }

  release.tracks.forEach((_, index) => {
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
            <h2 id="preview-title" class="mt-1 truncate text-2xl font-bold">
              {{ preview.artist }}
            </h2>
            <p class="mt-1 text-sm text-muted">
              {{ releases.length }} releases · {{ totalTracks }} tracks
            </p>
          </div>
          <button
            ref="closeButton"
            type="button"
            aria-label="Close preview"
            :disabled="busy"
            class="rounded-md px-2 py-1 text-xl leading-none text-muted transition hover:bg-white/10 hover:text-white disabled:opacity-40"
            @click="close"
          >
            ×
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
                  class="h-4 w-4 shrink-0 accent-accent"
                  :checked="isReleaseSelected(release)"
                  :indeterminate.prop="isReleasePartial(release)"
                  :aria-label="`Select all tracks from ${release.title}`"
                  @change="toggleRelease(release)"
                />

                <button
                  type="button"
                  class="flex min-w-0 flex-1 items-center gap-3 text-left"
                  :aria-expanded="!!expanded[release.id]"
                  @click="toggleExpanded(release)"
                >
                  <span class="min-w-0 flex-1">
                    <span class="block truncate text-sm font-medium">{{ release.title }}</span>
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
                      'text-muted transition',
                      expanded[release.id] ? 'rotate-180' : '',
                    ]"
                    aria-hidden="true"
                  >
                    ▾
                  </span>
                </button>
              </div>

              <ul v-if="expanded[release.id]" class="border-t border-white/5 px-3 py-1">
                <li v-for="(track, index) in release.tracks" :key="`${release.id}-${index}`">
                  <label
                    class="flex cursor-pointer items-center gap-3 rounded-md px-2 py-1.5 text-sm transition hover:bg-white/5"
                  >
                    <input
                      type="checkbox"
                      class="h-4 w-4 shrink-0 accent-accent"
                      :checked="!!selected[trackKey(release, index)]"
                      @change="toggleTrack(release, index)"
                    />
                    <span class="min-w-0 flex-1 truncate">{{ track.title }}</span>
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
              class="rounded-md px-3 py-2 text-sm text-muted transition hover:text-white disabled:opacity-40"
              @click="close"
            >
              Cancel
            </button>
            <button
              type="button"
              :disabled="!selectedTracks.length || busy"
              class="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-black transition hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-50"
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
