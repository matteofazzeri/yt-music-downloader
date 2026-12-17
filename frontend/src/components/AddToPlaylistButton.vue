<script setup>
import { nextTick, onUnmounted, ref } from 'vue'

const props = defineProps({
  track: { type: Object, required: true },
  playlists: { type: Array, default: () => [] },
})

const emit = defineEmits(['add', 'create'])

const open = ref(false)
const trigger = ref(null)
const menu = ref(null)
const menuStyle = ref({})

function positionMenu() {
  const rect = trigger.value?.getBoundingClientRect()
  if (!rect) return

  const width = 208
  const estimatedHeight = Math.min(288, 52 + props.playlists.length * 38)
  const left = Math.min(Math.max(8, rect.right - width), window.innerWidth - width - 8)
  const top = Math.max(
    8,
    Math.min(rect.bottom + 4, window.innerHeight - estimatedHeight - 8),
  )

  menuStyle.value = {
    left: `${left}px`,
    top: `${top}px`,
    width: `${width}px`,
  }
}

function onOutside(event) {
  if (menu.value?.contains(event.target) || trigger.value?.contains(event.target)) return
  close()
}

function onKeydown(event) {
  if (event.key !== 'Escape') return
  event.preventDefault()
  close(true)
}

function onScroll(event) {
  if (menu.value?.contains(event.target)) return
  close()
}

function close(returnFocus = false) {
  if (!open.value) return
  open.value = false
  window.removeEventListener('pointerdown', onOutside, true)
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('scroll', onScroll, true)
  window.removeEventListener('resize', onScroll)
  if (returnFocus) nextTick(() => trigger.value?.focus())
}

async function toggle() {
  if (open.value) {
    close()
    return
  }

  open.value = true
  positionMenu()
  window.addEventListener('pointerdown', onOutside, true)
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('scroll', onScroll, true)
  window.addEventListener('resize', onScroll)
  await nextTick()
  menu.value?.querySelector('button')?.focus()
}

function trackKey() {
  return props.track.track_key || props.track.id
}

function choose(playlistId) {
  emit('add', { trackId: trackKey(), playlistId })
  close(true)
}

function createNew() {
  emit('create', trackKey())
  close(true)
}

onUnmounted(close)
</script>

<template>
  <button
    ref="trigger"
    type="button"
    class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-muted transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
    :aria-label="`Add ${track.title} to playlist`"
    aria-haspopup="menu"
    :aria-expanded="open"
    title="Add to playlist"
    @click.stop="toggle"
  >
    <svg viewBox="0 0 24 24" class="h-5 w-5" fill="currentColor" aria-hidden="true">
      <path d="M3 6h11v2H3V6zm0 5h11v2H3v-2zm0 5h7v2H3v-2zm14-6h2v3h3v2h-3v3h-2v-3h-3v-2h3v-3z" />
    </svg>
  </button>

  <Teleport to="body">
    <div
      v-if="open"
      ref="menu"
      role="menu"
      :aria-label="`Add ${track.title} to playlist`"
      class="fixed z-40 max-h-72 overflow-y-auto rounded-lg border border-white/10 bg-panel p-1.5 text-sm"
      :style="menuStyle"
      @click.stop
    >
      <p
        class="px-2.5 py-1.5 text-[11px] font-semibold uppercase tracking-[0.2em] text-muted"
        aria-hidden="true"
      >
        Add to playlist
      </p>

      <button
        v-for="playlist in playlists"
        :key="playlist.id"
        type="button"
        role="menuitem"
        class="flex w-full items-center justify-between gap-2 rounded-md px-2.5 py-2 text-left text-muted transition hover:bg-white/5 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        @click="choose(playlist.id)"
      >
        <span class="truncate">{{ playlist.name }}</span>
        <span class="shrink-0 text-[11px] tabular-nums text-muted">{{ playlist.track_count }}</span>
      </button>

      <p v-if="!playlists.length" class="px-2.5 py-1.5 text-xs text-muted">
        No playlists yet.
      </p>

      <div class="my-1 border-t border-white/10" role="presentation"></div>

      <button
        type="button"
        role="menuitem"
        class="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left font-medium text-white transition hover:bg-white/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        @click="createNew"
      >
        <svg viewBox="0 0 24 24" class="h-4 w-4 text-muted" fill="currentColor" aria-hidden="true">
          <path d="M11 5h2v6h6v2h-6v6h-2v-6H5v-2h6V5z" />
        </svg>
        New playlist
      </button>
    </div>
  </Teleport>
</template>
