<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { formatTime } from '../format.js'

const props = defineProps({
  tracks: { type: Array, default: () => [] },
  currentIndex: { type: Number, default: -1 },
})

const emit = defineEmits(['close', 'select', 'remove', 'move'])

const closeButton = ref(null)

function isCurrent(index) {
  return index === props.currentIndex
}

function onKeydown(event) {
  if (event.key === 'Escape') emit('close')
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  closeButton.value?.focus()
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <Teleport to="body">
    <aside
      id="queue-panel"
      aria-label="Play queue"
      class="fixed bottom-28 right-3 top-3 z-30 flex w-[calc(100%-1.5rem)] max-w-sm flex-col overflow-hidden rounded-xl border border-white/10 bg-panel sm:w-80"
    >
      <header class="flex items-start justify-between gap-4 border-b border-white/10 px-4 py-3">
        <div>
          <p class="text-[11px] font-semibold uppercase tracking-[0.3em] text-muted">Queue</p>
          <p class="mt-1 text-xs text-muted">
            {{ tracks.length }} {{ tracks.length === 1 ? 'track' : 'tracks' }}
          </p>
        </div>
        <button
          ref="closeButton"
          type="button"
          aria-label="Close queue"
          class="rounded-md px-2 py-1 text-xl leading-none text-muted transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          @click="emit('close')"
        >
          ×
        </button>
      </header>

      <p v-if="!tracks.length" class="px-4 py-6 text-sm text-muted">
        Queue is empty. Play a track to start one.
      </p>

      <ol v-else class="min-h-0 flex-1 overflow-y-auto p-2">
        <li
          v-for="(track, index) in tracks"
          :key="track.id"
          class="flex items-center gap-1 rounded-md pr-1 transition"
          :class="isCurrent(index) ? 'bg-white/5' : 'hover:bg-white/5'"
        >
          <button
            type="button"
            class="flex min-w-0 flex-1 items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            :aria-current="isCurrent(index) ? 'true' : undefined"
            @click="emit('select', index)"
          >
            <span
              v-if="isCurrent(index)"
              class="w-4 shrink-0 text-right text-xs text-accent"
              title="Now playing"
              aria-hidden="true"
            >♪</span>
            <span v-else class="w-4 shrink-0 text-right text-[11px] tabular-nums text-muted">
              {{ index + 1 }}
            </span>
            <span class="min-w-0 flex-1">
              <span class="block truncate font-medium">{{ track.title }}</span>
              <span class="block truncate text-xs text-muted">
                {{ track.artist }} · {{ formatTime(track.duration) }}
              </span>
            </span>
          </button>

          <button
            type="button"
            :disabled="index === 0"
            :aria-label="`Move ${track.title} up`"
            title="Move up"
            class="rounded px-1 py-0.5 text-xs leading-none text-muted transition hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-20 disabled:hover:text-muted"
            @click="emit('move', index, -1)"
          >
            ↑
          </button>
          <button
            type="button"
            :disabled="index === tracks.length - 1"
            :aria-label="`Move ${track.title} down`"
            title="Move down"
            class="rounded px-1 py-0.5 text-xs leading-none text-muted transition hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-20 disabled:hover:text-muted"
            @click="emit('move', index, 1)"
          >
            ↓
          </button>
          <button
            type="button"
            :disabled="isCurrent(index)"
            :aria-label="`Remove ${track.title} from queue`"
            :title="isCurrent(index) ? 'Cannot remove the playing track' : 'Remove from queue'"
            class="rounded px-1 py-0.5 text-xs leading-none text-muted transition hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-20 disabled:hover:text-muted"
            @click="emit('remove', index)"
          >
            ✕
          </button>
        </li>
      </ol>
    </aside>
  </Teleport>
</template>
