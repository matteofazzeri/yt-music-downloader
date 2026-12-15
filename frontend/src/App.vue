<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import AlbumView from './components/AlbumView.vue'
import ArtistsView from './components/ArtistsView.vue'
import DownloadForm from './components/DownloadForm.vue'
import Library from './components/Library.vue'
import Player from './components/Player.vue'
import QueuePanel from './components/QueuePanel.vue'
import SearchView from './components/SearchView.vue'
import { nextIndex, previousIndex, shuffleWithFirst } from './queue.js'

const tracks = ref([])
const loading = ref(true)
const error = ref('')

const currentView = ref('home')
const selectedArtist = ref(null)
const selectedAlbum = ref(null)

const searchQuery = ref('')
const viewBeforeSearch = ref('home')

const playQueue = ref([])
const currentIndex = ref(-1)
const queueOpen = ref(false)
const shuffle = ref(false)
const repeat = ref('off')
const player = ref(null)

const REPEAT_MODES = ['off', 'all', 'one']

const artists = computed(() => {
  const grouped = {}

  for (const track of tracks.value) {
    const artist = grouped[track.artist] ?? (grouped[track.artist] = { albums: {} })
    const album = artist.albums[track.album] ?? (artist.albums[track.album] = [])
    album.push(track)
  }

  return grouped
})

const artistNames = computed(() =>
  Object.keys(artists.value).sort((a, b) => a.localeCompare(b)),
)

const albumTracks = computed(() => {
  if (!selectedArtist.value || !selectedAlbum.value) return []
  return artists.value[selectedArtist.value]?.albums[selectedAlbum.value] ?? []
})

const likedTracks = computed(() => tracks.value.filter((track) => track.favorited))

const searchResults = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  const results = { artists: [], albums: [], tracks: [] }
  if (!query) return results

  for (const [artistName, artist] of Object.entries(artists.value)) {
    if (artistName.toLowerCase().includes(query)) results.artists.push(artistName)

    for (const [albumName, list] of Object.entries(artist.albums)) {
      if (albumName.toLowerCase().includes(query)) {
        results.albums.push({
          artist: artistName,
          album: albumName,
          cover: list.find((track) => track.cover)?.cover ?? null,
          cover_url: list.find((track) => track.cover_url)?.cover_url ?? null,
          count: list.length,
        })
      }

      for (const track of list) {
        if (track.title.toLowerCase().includes(query)) results.tracks.push(track)
      }
    }
  }

  return results
})

const currentTrack = computed(() => playQueue.value[currentIndex.value] ?? null)
const hasPrevious = computed(
  () =>
    previousIndex(currentIndex.value, playQueue.value.length, repeat.value) !==
    currentIndex.value,
)
const hasNext = computed(
  () => nextIndex(currentIndex.value, playQueue.value.length, repeat.value) !== currentIndex.value,
)

async function loadLibrary() {
  loading.value = true
  error.value = ''

  try {
    const response = await fetch('/api/library')
    if (!response.ok) throw new Error(`HTTP ${response.status}`)

    const data = await response.json()
    tracks.value = data.tracks ?? []
  } catch (err) {
    error.value = `Could not load the library: ${err.message}`
  } finally {
    loading.value = false
  }
}

function playAt(queue, track) {
  const list = shuffle.value ? shuffleWithFirst(queue, track.id) : [...queue]
  const index = list.findIndex((item) => item.id === track.id)
  if (index === -1) return

  playQueue.value = list
  currentIndex.value = index
}

function playTrack(track) {
  playAt(tracks.value, track)
}

function playAlbumTrack(track) {
  playAt(albumTracks.value, track)
}

function playAlbum(albumName) {
  if (!selectedArtist.value) return

  const queue = artists.value[selectedArtist.value]?.albums[albumName] ?? []
  if (queue.length) playAt(queue, queue[0])
}

function shuffleAlbum(albumName) {
  if (!selectedArtist.value) return

  const queue = artists.value[selectedArtist.value]?.albums[albumName] ?? []
  if (queue.length) {
    shuffle.value = true
    playAt(queue, queue[0])
  }
}

function playArtist(name) {
  const queue = Object.values(artists.value[name]?.albums ?? {}).flat()
  if (queue.length) playAt(queue, queue[0])
}

function playLiked(track) {
  playAt(likedTracks.value, track)
}

function playAllLiked() {
  if (likedTracks.value.length) playAt(likedTracks.value, likedTracks.value[0])
}

function shuffleLiked() {
  if (likedTracks.value.length) {
    shuffle.value = true
    playAt(likedTracks.value, likedTracks.value[0])
  }
}

function clearSearch() {
  searchQuery.value = ''
}

function onSearchInput(event) {
  searchQuery.value = event.target.value

  if (searchQuery.value.trim()) {
    if (currentView.value !== 'search') {
      viewBeforeSearch.value = currentView.value
      currentView.value = 'search'
    }
  } else if (currentView.value === 'search') {
    currentView.value = viewBeforeSearch.value
  }
}

function openSearchAlbum(artistName, albumName) {
  selectArtist(artistName)
  selectAlbum(albumName)
}

function playSearchTrack(track) {
  playAt(searchResults.value.tracks, track)
  clearSearch()
  currentView.value = viewBeforeSearch.value
}

function showHome() {
  clearSearch()
  currentView.value = 'home'
  selectedArtist.value = null
  selectedAlbum.value = null
}

function showArtists() {
  clearSearch()
  currentView.value = 'artists'
  selectedArtist.value = null
  selectedAlbum.value = null
}

function showLiked() {
  clearSearch()
  currentView.value = 'liked'
  selectedArtist.value = null
  selectedAlbum.value = null
}

function selectArtist(name) {
  clearSearch()
  currentView.value = 'artists'
  selectedArtist.value = name
  selectedAlbum.value = null
}

function selectAlbum(name) {
  clearSearch()
  currentView.value = 'album'
  selectedAlbum.value = name
}

function backToAlbums() {
  clearSearch()
  currentView.value = 'artists'
  selectedAlbum.value = null
}

function toggleShuffle() {
  shuffle.value = !shuffle.value
  if (!shuffle.value || playQueue.value.length < 2) return

  const currentId = currentTrack.value?.id
  playQueue.value = shuffleWithFirst(playQueue.value, currentId)
  if (currentId) currentIndex.value = 0
}

function cycleRepeat() {
  const index = REPEAT_MODES.indexOf(repeat.value)
  repeat.value = REPEAT_MODES[(index + 1) % REPEAT_MODES.length]
}

function toggleQueue() {
  if (queueOpen.value) closeQueue()
  else queueOpen.value = true
}

function closeQueue() {
  queueOpen.value = false
  nextTick(() => player.value?.focusQueueToggle())
}

function selectQueueTrack(index) {
  if (index >= 0 && index < playQueue.value.length) currentIndex.value = index
}

function removeQueueTrack(index) {
  if (index === currentIndex.value) return
  if (index < 0 || index >= playQueue.value.length) return

  playQueue.value.splice(index, 1)
  if (index < currentIndex.value) currentIndex.value -= 1
}

function moveQueueTrack(index, offset) {
  const queue = playQueue.value
  const target = index + offset
  if (index < 0 || index >= queue.length || target < 0 || target >= queue.length) return

  ;[queue[index], queue[target]] = [queue[target], queue[index]]
  if (currentIndex.value === index) currentIndex.value = target
  else if (currentIndex.value === target) currentIndex.value = index
}

function previous() {
  currentIndex.value = previousIndex(
    currentIndex.value,
    playQueue.value.length,
    repeat.value,
  )
}

function next() {
  currentIndex.value = nextIndex(currentIndex.value, playQueue.value.length, repeat.value)
}

function onTrackEnded() {
  if (currentIndex.value < 0) return

  if (repeat.value === 'one') {
    player.value?.replay()
    return
  }

  const index = nextIndex(currentIndex.value, playQueue.value.length, repeat.value)
  if (index !== currentIndex.value) {
    currentIndex.value = index
  } else if (repeat.value === 'all') {
    player.value?.replay()
  }
}

onMounted(loadLibrary)
</script>

<template>
  <div class="flex h-screen flex-col overflow-hidden bg-canvas text-white">
    <div class="flex min-h-0 flex-1">
      <aside class="flex w-72 shrink-0 flex-col gap-4 border-r border-white/5 bg-sidebar p-4">
        <div class="flex items-center gap-2 px-2 py-1">
          <span class="flex h-9 w-9 items-center justify-center rounded-full bg-accent text-lg font-black text-black">
            ♪
          </span>
          <span class="text-lg font-bold tracking-tight">LinkThatArtist</span>
        </div>

        <nav class="space-y-1 text-sm">
          <button
            type="button"
            class="w-full rounded-md px-3 py-2 text-left font-medium transition"
            :class="currentView === 'home' ? 'bg-white/10 text-white' : 'text-muted hover:bg-white/5 hover:text-white'"
            @click="showHome"
          >
            Home
          </button>
          <button
            type="button"
            class="w-full rounded-md px-3 py-2 text-left font-medium transition"
            :class="currentView === 'liked' ? 'bg-white/10 text-white' : 'text-muted hover:bg-white/5 hover:text-white'"
            @click="showLiked"
          >
            Liked Songs
          </button>
          <button
            type="button"
            class="w-full rounded-md px-3 py-2 text-left font-medium transition"
            :class="
              currentView === 'artists' || currentView === 'album'
                ? 'bg-white/10 text-white'
                : 'text-muted hover:bg-white/5 hover:text-white'
            "
            @click="showArtists"
          >
            Artists
          </button>
        </nav>

        <div class="min-h-0 flex-1 overflow-y-auto rounded-lg bg-panel/60 p-3">
          <p class="px-1 text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">Your artists</p>
          <p v-if="!artistNames.length" class="mt-3 px-1 text-sm text-muted">No artists yet.</p>
          <div v-else class="mt-2 space-y-0.5">
            <button
              v-for="name in artistNames"
              :key="name"
              type="button"
              class="w-full truncate rounded-md px-2 py-1.5 text-left text-sm transition"
              :class="
                selectedArtist === name
                  ? 'bg-white/10 text-white'
                  : 'text-muted hover:bg-white/5 hover:text-white'
              "
              @click="selectArtist(name)"
            >
              {{ name }}
            </button>
          </div>
        </div>

        <DownloadForm
          :library-tracks="tracks"
          :current-track="currentTrack"
          @download-completed="loadLibrary"
        />
      </aside>

      <main class="min-w-0 flex-1 overflow-y-auto">
        <header class="sticky top-0 z-10 flex items-center gap-4 border-b border-white/5 bg-canvas/80 px-6 py-4 backdrop-blur">
          <input
            :value="searchQuery"
            type="search"
            aria-label="Search songs, albums, artists"
            placeholder="Search songs, albums, artists"
            class="w-full max-w-xl rounded-full border border-white/10 bg-panel px-4 py-2 text-sm placeholder:text-muted focus:border-accent focus:outline-none"
            @input="onSearchInput"
          />
        </header>
        <div class="p-6">
          <p v-if="error" class="rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-300">{{ error }}</p>
          <p v-else-if="loading" class="text-sm text-muted">Loading…</p>
          <template v-else>
            <Library
              v-if="currentView === 'home'"
              :tracks="tracks"
              :current-track="currentTrack"
              @select-track="playTrack"
            />
            <Library
              v-else-if="currentView === 'liked'"
              :tracks="likedTracks"
              :current-track="currentTrack"
              :show-actions="true"
              :shuffle="shuffle"
              eyebrow="Your favorites"
              heading="Liked Songs"
              empty-text="No liked songs yet. Tap the heart on a track."
              @select-track="playLiked"
              @play-all="playAllLiked"
              @shuffle-all="shuffleLiked"
            />
            <ArtistsView
              v-else-if="currentView === 'artists'"
              :artists="artists"
              :artist="selectedArtist"
              :current-track="currentTrack"
              @back="showArtists"
              @select-artist="selectArtist"
              @select-album="selectAlbum"
              @play-artist="playArtist"
              @play-album="playAlbum"
            />
            <SearchView
              v-else-if="currentView === 'search'"
              :query="searchQuery"
              :results="searchResults"
              :current-track="currentTrack"
              @select-artist="selectArtist"
              @select-album="openSearchAlbum"
              @select-track="playSearchTrack"
            />
            <AlbumView
              v-else
              :artist="selectedArtist"
              :album="selectedAlbum"
              :tracks="albumTracks"
              :current-track="currentTrack"
              :shuffle="shuffle"
              @back="backToAlbums"
              @select-track="playAlbumTrack"
              @play-album="playAlbum"
              @shuffle-album="shuffleAlbum"
            />
          </template>
        </div>
      </main>
    </div>

    <Player
      ref="player"
      :track="currentTrack"
      :has-previous="hasPrevious"
      :has-next="hasNext"
      :shuffle="shuffle"
      :repeat="repeat"
      :queue-open="queueOpen"
      class="shrink-0"
      @previous="previous"
      @next="next"
      @ended="onTrackEnded"
      @toggle-shuffle="toggleShuffle"
      @cycle-repeat="cycleRepeat"
      @toggle-queue="toggleQueue"
    />

    <QueuePanel
      v-if="queueOpen"
      :tracks="playQueue"
      :current-index="currentIndex"
      @close="closeQueue"
      @select="selectQueueTrack"
      @remove="removeQueueTrack"
      @move="moveQueueTrack"
    />
  </div>
</template>
