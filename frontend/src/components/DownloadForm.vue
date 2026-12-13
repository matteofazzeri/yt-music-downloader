<script setup>
import { computed, onUnmounted, ref } from 'vue'

const emit = defineEmits(['download-completed'])

const STATUS_LABELS = {
  queued: 'Queued',
  running: 'Running',
  done: 'Done',
  error: 'Error',
}

const STATUS_CLASSES = {
  queued: 'bg-white/10 text-muted',
  running: 'bg-amber-400/15 text-amber-300',
  done: 'bg-accent/15 text-accent',
  error: 'bg-red-500/15 text-red-300',
}

const mode = ref('artist')
const target = ref('')
const job = ref(null)
const error = ref('')
const submitting = ref(false)
let timer = null

const statusLabel = computed(() => STATUS_LABELS[job.value?.state] ?? 'Queued')
const statusClass = computed(() => STATUS_CLASSES[job.value?.state] ?? STATUS_CLASSES.queued)

function stopPolling() {
  if (!timer) return

  clearInterval(timer)
  timer = null
}

async function poll() {
  if (!job.value) return

  try {
    const response = await fetch('/api/jobs')
    if (!response.ok) throw new Error(`HTTP ${response.status}`)

    const data = await response.json()
    const match = data.jobs.find((item) => item.id === job.value.id)
    if (!match) return

    job.value = match
    if (match.state === 'done') {
      stopPolling()
      emit('download-completed')
    } else if (match.state === 'error') {
      stopPolling()
    }
  } catch {
    // Transient failures: keep polling.
  }
}

async function submit() {
  const value = target.value.trim()
  if (!value || submitting.value) return

  error.value = ''
  submitting.value = true

  try {
    const response = await fetch('/api/download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: mode.value, target: value }),
    })
    const data = await response.json()

    if (!response.ok) throw new Error(data.detail || `HTTP ${response.status}`)

    job.value = data.job
    target.value = ''
    stopPolling()
    timer = setInterval(poll, 2000)
  } catch (err) {
    error.value = err.message
  } finally {
    submitting.value = false
  }
}

onUnmounted(stopPolling)
</script>

<template>
  <section class="rounded-xl border border-white/10 bg-panel p-4">
    <div class="mb-3 flex items-center justify-between">
      <h2 class="text-sm font-semibold">Add music</h2>
      <span class="text-[10px] font-semibold uppercase tracking-[0.2em] text-muted">Jobs</span>
    </div>

    <div class="mb-3 grid grid-cols-2 gap-1 rounded-lg bg-black/30 p-1 text-xs">
      <button
        type="button"
        :class="[
          'rounded-md px-2 py-1.5 font-medium transition',
          mode === 'artist' ? 'bg-white/10 text-white' : 'text-muted hover:text-white',
        ]"
        @click="mode = 'artist'"
      >
        Artist
      </button>
      <button
        type="button"
        :class="[
          'rounded-md px-2 py-1.5 font-medium transition',
          mode === 'url' ? 'bg-white/10 text-white' : 'text-muted hover:text-white',
        ]"
        @click="mode = 'url'"
      >
        YouTube URL
      </button>
    </div>

    <form class="space-y-2" @submit.prevent="submit">
      <input
        v-model="target"
        type="text"
        :aria-label="mode === 'artist' ? 'Artist name' : 'YouTube URL'"
        :placeholder="mode === 'artist' ? 'Artist name' : 'https://www.youtube.com/watch?v=…'"
        class="w-full rounded-md border border-white/10 bg-black/30 px-3 py-2 text-sm placeholder:text-muted focus:border-accent focus:outline-none"
      />

      <button
        type="submit"
        :disabled="submitting || !target.trim()"
        class="w-full rounded-md bg-accent px-3 py-2 text-sm font-semibold text-black transition hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-50"
      >
        {{ submitting ? 'Starting…' : 'Download' }}
      </button>
    </form>

    <p v-if="error" class="mt-2 text-xs text-red-300">{{ error }}</p>

    <div v-if="job" class="mt-3 rounded-md border border-white/10 bg-black/30 px-3 py-2 text-xs">
      <div class="flex items-center justify-between gap-2">
        <span class="truncate text-muted">{{ job.target }}</span>
        <span :class="['rounded-full px-2 py-0.5 font-semibold', statusClass]">
          {{ statusLabel }}
        </span>
      </div>
    </div>
  </section>
</template>
