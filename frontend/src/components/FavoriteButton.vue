<script setup>
const props = defineProps({
  track: { type: Object, required: true },
})

async function toggle() {
  const next = !props.track.favorited
  props.track.favorited = next
  const key = props.track.track_key || props.track.id

  try {
    const response = await fetch(`/api/favorites/${encodeURIComponent(key)}`, {
      method: next ? 'POST' : 'DELETE',
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
  } catch {
    props.track.favorited = !next
  }
}
</script>

<template>
  <button
    type="button"
    :aria-pressed="!!track.favorited"
    :aria-label="track.favorited ? `Remove ${track.title} from Liked Songs` : `Add ${track.title} to Liked Songs`"
    :title="track.favorited ? 'Remove from Liked Songs' : 'Add to Liked Songs'"
    class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
    :class="track.favorited ? 'text-accent hover:bg-white/10' : 'text-muted hover:bg-white/10 hover:text-white'"
    @click.stop="toggle"
  >
    <svg
      viewBox="0 0 24 24"
      class="h-5 w-5"
      :fill="track.favorited ? 'currentColor' : 'none'"
      stroke="currentColor"
      stroke-width="1.8"
      aria-hidden="true"
    >
      <path d="M12 20.5s-7.2-4.4-9.2-8.6A5.1 5.1 0 0 1 12 6.2a5.1 5.1 0 0 1 9.2 5.7c-2 4.2-9.2 8.6-9.2 8.6Z" stroke-linejoin="round" />
    </svg>
  </button>
</template>
