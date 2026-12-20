<script setup>
import { computed, onUnmounted, ref } from 'vue'
import Icon from './Icon.vue'
import PreviewModal from './PreviewModal.vue'

defineProps({
  libraryTracks: { type: Array, default: () => [] },
  currentTrack: { type: Object, default: null },
})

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
const searchJobs = ref([])
const error = ref('')
const searching = ref(false)
const submitting = ref(false)
const preview = ref(null)
const previewError = ref('')
const selecting = ref(false)
let timer = null
let completedJobId = null

const activeSearchJobs = computed(() =>
  searchJobs.value.filter((item) => item.state === 'queued' || item.state === 'running'),
)
const busy = computed(() => searching.value || submitting.value)

function statusLabel(state) {
  return STATUS_LABELS[state] ?? 'Queued'
}

function statusClass(state) {
  return STATUS_CLASSES[state] ?? STATUS_CLASSES.queued
}

function stopPolling() {
  if (!timer) return

  clearInterval(timer)
  timer = null
}

function ensurePolling() {
  if (!timer) timer = setInterval(poll, 2000)
}

function stopPollingIfIdle() {
  const downloadActive =
    job.value && (job.value.state === 'queued' || job.value.state === 'running')
  if (!downloadActive && !activeSearchJobs.value.length) stopPolling()
}

async function poll() {
  if (!job.value && !activeSearchJobs.value.length) {
    stopPolling()
    return
  }

  try {
    const response = await fetch('/api/jobs')
    if (!response.ok) throw new Error(`HTTP ${response.status}`)

    const data = await response.json()

    if (job.value) {
      const match = data.jobs.find((item) => item.id === job.value.id)
      if (match) {
        job.value = match
        if (match.state === 'done' && completedJobId !== match.id) {
          completedJobId = match.id
          emit('download-completed')
        }
      }
    }

    searchJobs.value = searchJobs.value
      .map((item) => data.jobs.find((candidate) => candidate.id === item.id) ?? item)
      .filter((item) => item.state === 'queued' || item.state === 'running')

    stopPollingIfIdle()
  } catch {
    // Transient failures: keep polling.
  }
}

function detailMessage(data, status) {
  if (typeof data?.detail === 'string') return data.detail
  if (Array.isArray(data?.detail)) return data.detail.map((item) => item.msg).join(', ')
  return `HTTP ${status}`
}

async function startDownload(payload) {
  const response = await fetch('/api/download', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await response.json()

  if (!response.ok) throw new Error(detailMessage(data, response.status))

  job.value = data.job
  completedJobId = null
  target.value = ''
  ensurePolling()
}

async function searchArtist(name) {
  searching.value = true
  error.value = ''

  try {
    const response = await fetch('/api/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target: name }),
    })
    const data = await response.json()

    if (!response.ok) throw new Error(detailMessage(data, response.status))

    if (response.status === 202) {
      const searchJob = data.job
      target.value = ''
      searchJobs.value = [
        ...searchJobs.value.filter((item) => item.id !== searchJob.id),
        searchJob,
      ]
      ensurePolling()
      return
    }

    if (!data.releases?.length) {
      error.value = `No releases found for ${data.artist || name}.`
      return
    }

    preview.value = data
    previewError.value = ''
  } catch (err) {
    error.value = err.message
  } finally {
    searching.value = false
  }
}

async function openArtist(name) {
  const value = (name || '').trim()
  if (!value || busy.value) return
  mode.value = 'artist'
  await searchArtist(value)
}

async function submit() {
  const value = target.value.trim()
  if (!value || busy.value) return

  if (mode.value === 'artist') {
    await searchArtist(value)
    return
  }

  submitting.value = true
  error.value = ''

  try {
    await startDownload({ mode: 'url', target: value })
  } catch (err) {
    error.value = err.message
  } finally {
    submitting.value = false
  }
}

function setMode(value) {
  mode.value = value
  error.value = ''
}

function closePreview() {
  preview.value = null
  previewError.value = ''
}

async function downloadSelection(tracks) {
  if (!tracks.length || selecting.value) return

  selecting.value = true
  previewError.value = ''

  try {
    await startDownload({ mode: 'selection', tracks })
    closePreview()
  } catch (err) {
    previewError.value = err.message
  } finally {
    selecting.value = false
  }
}

defineExpose({ openArtist })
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
        :disabled="busy"
        :class="[
          'rounded-md px-2 py-1.5 font-medium transition disabled:opacity-40',
          mode === 'artist' ? 'bg-white/10 text-white' : 'text-muted hover:text-white',
        ]"
        @click="setMode('artist')"
      >
        Artist
      </button>
      <button
        type="button"
        :disabled="busy"
        :class="[
          'rounded-md px-2 py-1.5 font-medium transition disabled:opacity-40',
          mode === 'url' ? 'bg-white/10 text-white' : 'text-muted hover:text-white',
        ]"
        @click="setMode('url')"
      >
        YouTube URL
      </button>
    </div>

    <form class="space-y-2" @submit.prevent="submit">
      <input
        v-model="target"
        type="text"
        :disabled="busy"
        :aria-label="mode === 'artist' ? 'Artist name' : 'YouTube URL'"
        :placeholder="mode === 'artist' ? 'Artist name' : 'https://www.youtube.com/watch?v=…'"
        class="w-full rounded-md border border-white/10 bg-black/30 px-3 py-2 text-sm placeholder:text-muted focus:border-accent focus:outline-none disabled:opacity-60"
      />

      <button
        type="submit"
        :disabled="busy || !target.trim()"
        class="w-full rounded-md bg-accent px-3 py-2 text-sm font-semibold text-black transition hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-50"
      >
        {{ searching ? 'Searching…' : submitting ? 'Starting…' : (mode === 'artist' ? 'Search' : 'Download') }}
      </button>
    </form>

    <p v-if="error" class="mt-2 text-xs text-red-300">{{ error }}</p>

    <div v-if="activeSearchJobs.length" class="mt-3 space-y-1.5">
      <p class="px-1 text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">
        Search queue
      </p>
      <div
        v-for="item in activeSearchJobs"
        :key="item.id"
        class="flex items-center justify-between gap-2 rounded-md border border-white/10 bg-black/30 px-3 py-2 text-xs"
      >
        <span class="flex min-w-0 items-center gap-2">
          <span
            v-if="item.state === 'running'"
            class="h-3.5 w-3.5 shrink-0 animate-spin rounded-full border-2 border-white/20 border-t-accent"
            aria-hidden="true"
          />
          <Icon v-else name="search" class="h-3.5 w-3.5 shrink-0 text-muted" />
          <span class="truncate text-muted">{{ item.target }}</span>
        </span>
        <span :class="['shrink-0 rounded-full px-2 py-0.5 font-semibold', statusClass(item.state)]">
          {{ statusLabel(item.state) }}
        </span>
      </div>
    </div>

    <div v-if="job" class="mt-3 rounded-md border border-white/10 bg-black/30 px-3 py-2 text-xs">
      <div class="flex items-center justify-between gap-2">
        <span class="truncate text-muted">{{ job.target }}</span>
        <span :class="['shrink-0 rounded-full px-2 py-0.5 font-semibold', statusClass(job.state)]">
          {{ statusLabel(job.state) }}
        </span>
      </div>
    </div>

    <PreviewModal
      v-if="preview"
      :preview="preview"
      :library-tracks="libraryTracks"
      :current-track="currentTrack"
      :busy="selecting"
      :error="previewError"
      @close="closePreview"
      @download="downloadSelection"
    />
  </section>
</template>
