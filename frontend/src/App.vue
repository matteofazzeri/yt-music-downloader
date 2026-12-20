<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import AlbumView from './components/AlbumView.vue'
import ArtistsView from './components/ArtistsView.vue'
import DownloadForm from './components/DownloadForm.vue'
import Icon from './components/Icon.vue'
import Library from './components/Library.vue'
import NotificationBell from './components/NotificationBell.vue'
import Player from './components/Player.vue'
import PlaylistView from './components/PlaylistView.vue'
import QueuePanel from './components/QueuePanel.vue'
import SearchView from './components/SearchView.vue'
import SongDetailModal from './components/SongDetailModal.vue'
import { nextIndex, previousIndex, shuffleWithFirst } from './queue.js'

const tracks = ref([])
const loading = ref(true)
const error = ref('')

const currentView = ref('home')
const selectedArtist = ref(null)
const selectedAlbum = ref(null)
const playlists = ref([])
const selectedPlaylistId = ref(null)
const selectedPlaylist = ref(null)

const searchQuery = ref('')
const viewBeforeSearch = ref('home')

function trackKey(track) {
  return track?.track_key || track?.id
}

const playQueue = ref([])
const currentIndex = ref(-1)
const queueOpen = ref(false)
const detailOpen = ref(false)
const currentTime = ref(0)
const shuffle = ref(false)
const repeat = ref('off')
const player = ref(null)
const downloadForm = ref(null)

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
const playlistTracks = computed(() => selectedPlaylist.value?.tracks ?? [])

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

function openArtistPreview(name) {
  downloadForm.value?.openArtist(name)
}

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

async function requestJson(url, options) {
  const response = await fetch(url, options)
  if (!response.ok) {
    let detail = `HTTP ${response.status}`
    try {
      const data = await response.json()
      if (data.detail) detail = data.detail
    } catch {}
    throw new Error(detail)
  }
  return response.json()
}

async function loadPlaylists() {
  try {
    const response = await fetch('/api/playlists')
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    playlists.value = await response.json()
  } catch (err) {
    console.error('Could not load playlists:', err)
  }
}

function promptPlaylistName(message, initial = '') {
  const value = window.prompt(message, initial)
  if (value === null) return null
  const name = value.trim()
  return name || null
}

async function createPlaylist() {
  const name = promptPlaylistName('Playlist name')
  if (!name) return

  try {
    const playlist = await requestJson('/api/playlists', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    })
    await loadPlaylists()
    await showPlaylist(playlist.id)
  } catch (err) {
    window.alert(`Could not create playlist: ${err.message}`)
  }
}

async function showPlaylist(id) {
  clearSearch()
  currentView.value = 'playlist'
  selectedArtist.value = null
  selectedAlbum.value = null
  selectedPlaylistId.value = id
  selectedPlaylist.value = null

  try {
    const data = await requestJson(`/api/playlists/${id}`)
    if (selectedPlaylistId.value === id && currentView.value === 'playlist') {
      selectedPlaylist.value = data
    }
  } catch (err) {
    if (selectedPlaylistId.value !== id) return
    selectedPlaylistId.value = null
    window.alert(`Could not open playlist: ${err.message}`)
    await loadPlaylists()
    showHome()
  }
}

async function refreshPlaylist(id) {
  try {
    const data = await requestJson(`/api/playlists/${id}`)
    if (selectedPlaylistId.value === id && currentView.value === 'playlist') {
      selectedPlaylist.value = data
    }
  } catch (err) {
    console.error(`Could not refresh playlist ${id}:`, err)
  }
}

async function renamePlaylist() {
  const playlist = selectedPlaylist.value
  if (!playlist) return

  const name = promptPlaylistName('Playlist name', playlist.name)
  if (!name || name === playlist.name) return

  try {
    const updated = await requestJson(`/api/playlists/${playlist.id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    })
    if (selectedPlaylistId.value === playlist.id) {
      selectedPlaylist.value = { ...selectedPlaylist.value, name: updated.name }
    }
    await loadPlaylists()
  } catch (err) {
    window.alert(`Could not rename playlist: ${err.message}`)
  }
}

async function addTrackToPlaylist({ trackId, playlistId }) {
  try {
    await requestJson(`/api/playlists/${playlistId}/tracks`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ track_id: trackId }),
    })
    await loadPlaylists()
    if (selectedPlaylistId.value === playlistId && currentView.value === 'playlist') {
      await refreshPlaylist(playlistId)
    }
  } catch (err) {
    window.alert(`Could not add track to playlist: ${err.message}`)
  }
}

async function addTrackToNewPlaylist(trackId) {
  const name = promptPlaylistName('Playlist name')
  if (!name) return

  try {
    const playlist = await requestJson('/api/playlists', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    })
    await requestJson(`/api/playlists/${playlist.id}/tracks`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ track_id: trackId }),
    })
    await loadPlaylists()
    if (selectedPlaylistId.value === playlist.id && currentView.value === 'playlist') {
      await refreshPlaylist(playlist.id)
    }
  } catch (err) {
    window.alert(`Could not add track to new playlist: ${err.message}`)
    await loadPlaylists()
  }
}

async function removePlaylistTrack(track) {
  const playlist = selectedPlaylist.value
  if (!playlist) return
  const key = trackKey(track)

  try {
    await requestJson(
      `/api/playlists/${playlist.id}/tracks/${encodeURIComponent(key)}`,
      { method: 'DELETE' },
    )
    if (selectedPlaylist.value?.id === playlist.id) {
      selectedPlaylist.value = {
        ...selectedPlaylist.value,
        tracks: selectedPlaylist.value.tracks.filter(
          (item) => trackKey(item) !== key,
        ),
      }
    }
    await loadPlaylists()
  } catch (err) {
    window.alert(`Could not remove track from playlist: ${err.message}`)
  }
}

async function movePlaylistTrack(index, offset) {
  const playlist = selectedPlaylist.value
  const tracks = playlist?.tracks
  if (!tracks) return

  const target = index + offset
  if (index < 0 || index >= tracks.length || target < 0 || target >= tracks.length) return

  const previous = [...tracks]
  ;[tracks[index], tracks[target]] = [tracks[target], tracks[index]]

  try {
    await requestJson(`/api/playlists/${playlist.id}/order`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ track_ids: tracks.map(trackKey) }),
    })
  } catch (err) {
    if (selectedPlaylist.value?.id === playlist.id) {
      selectedPlaylist.value = { ...selectedPlaylist.value, tracks: previous }
    }
    window.alert(`Could not reorder playlist: ${err.message}`)
  }
}

function playPlaylistTrack(track) {
  playAt(playlistTracks.value, track)
  openDetail()
}

function playPlaylist() {
  if (playlistTracks.value.length) playAt(playlistTracks.value, playlistTracks.value[0])
}

function shufflePlaylist() {
  if (playlistTracks.value.length) {
    shuffle.value = true
    playAt(playlistTracks.value, playlistTracks.value[0])
  }
}

function playAt(queue, track) {
  const list = shuffle.value ? shuffleWithFirst(queue, track.id) : [...queue]
  const index = list.findIndex((item) => item.id === track.id)
  if (index === -1) return

  const sameTrack = currentTrack.value?.id === track.id
  playQueue.value = list
  currentIndex.value = index
  if (sameTrack) nextTick(() => player.value?.play())
}

function playTrack(track) {
  playAt(tracks.value, track)
  openDetail()
}

function playAlbumTrack(track) {
  playAt(albumTracks.value, track)
  openDetail()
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
  openDetail()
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

function playAllLibrary() {
  if (tracks.value.length) playAt(tracks.value, tracks.value[0])
}

function shuffleLibrary() {
  if (tracks.value.length) {
    shuffle.value = true
    playAt(tracks.value, tracks.value[0])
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
  openDetail()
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
  else {
    queueOpen.value = true
    detailOpen.value = false
  }
}

function closeQueue() {
  queueOpen.value = false
  nextTick(() => player.value?.focusQueueToggle())
}

function openDetail() {
  if (!currentTrack.value) return
  detailOpen.value = true
  queueOpen.value = false
}

function openDetailForCurrent() {
  openDetail()
}

function closeDetail() {
  detailOpen.value = false
}

function selectArtistFromDetail(name) {
  selectArtist(name)
  closeDetail()
}

function selectAlbumFromDetail(artistName, albumName) {
  openSearchAlbum(artistName, albumName)
  closeDetail()
}

function onTimeUpdate(seconds) {
  currentTime.value = seconds
}

function seekTrack(seconds) {
  player.value?.seekTo(seconds)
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

onMounted(() => {
  loadLibrary()
  loadPlaylists()
})
</script>

<template>
  <div class="flex h-screen flex-col overflow-hidden bg-canvas text-white">
    <div class="flex min-h-0 flex-1">
      <aside class="flex w-72 shrink-0 flex-col gap-4 border-r border-white/5 bg-sidebar p-4">
        <div class="flex items-center gap-2 px-2 py-1">
          <span class="flex h-9 w-9 items-center justify-center rounded-full bg-accent text-black">
            <Icon name="note" class="h-5 w-5" />
          </span>
          <span class="font-display text-lg font-bold tracking-tight">yt-music-downloader</span>
        </div>

        <nav class="space-y-1 text-sm">
          <button
            type="button"
            class="hit-target w-full rounded-md px-3 py-2 text-left font-medium transition focus-ring"
            :class="currentView === 'home' ? 'bg-white/10 text-white' : 'text-muted hover:bg-white/5 hover:text-white'"
            @click="showHome"
          >
            Home
          </button>
          <button
            type="button"
            class="hit-target w-full rounded-md px-3 py-2 text-left font-medium transition focus-ring"
            :class="currentView === 'liked' ? 'bg-white/10 text-white' : 'text-muted hover:bg-white/5 hover:text-white'"
            @click="showLiked"
          >
            Liked Songs
          </button>
          <button
            type="button"
            class="hit-target w-full rounded-md px-3 py-2 text-left font-medium transition focus-ring"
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

        <div class="min-h-0 flex-1 space-y-3 overflow-y-auto">
          <section class="rounded-lg bg-panel/60 p-3">
            <div class="flex items-center justify-between gap-2">
              <p class="px-1 text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">Playlists</p>
              <button
                type="button"
                class="hit-target inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-md px-1.5 py-0.5 text-xs font-medium text-muted transition hover:bg-white/5 hover:text-white focus-ring"
                aria-label="New playlist"
                @click="createPlaylist"
              >
                <Icon name="plus" class="h-4 w-4" />
                New playlist
              </button>
            </div>
            <p v-if="!playlists.length" class="mt-2 px-1 text-xs text-muted">No playlists yet.</p>
            <div v-else class="mt-2 space-y-0.5">
              <button
                v-for="playlist in playlists"
                :key="playlist.id"
                type="button"
                class="hit-target flex w-full items-center justify-between gap-2 rounded-md px-2 py-1.5 text-left text-sm transition focus-ring"
                :class="
                  currentView === 'playlist' && selectedPlaylistId === playlist.id
                    ? 'bg-white/10 text-white'
                    : 'text-muted hover:bg-white/5 hover:text-white'
                "
                :aria-current="
                  currentView === 'playlist' && selectedPlaylistId === playlist.id
                    ? 'page'
                    : undefined
                "
                @click="showPlaylist(playlist.id)"
              >
                <span class="truncate">{{ playlist.name }}</span>
                <span class="shrink-0 text-xs tabular-nums text-muted">{{ playlist.track_count }}</span>
              </button>
            </div>
          </section>

          <section class="rounded-lg bg-panel/60 p-3">
            <p class="px-1 text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">Your artists</p>
            <p v-if="!artistNames.length" class="mt-3 px-1 text-sm text-muted">No artists yet.</p>
            <div v-else class="mt-2 space-y-0.5">
              <button
                v-for="name in artistNames"
                :key="name"
                type="button"
                class="hit-target flex w-full items-center rounded-md px-2 py-1.5 text-left text-sm transition focus-ring"
                :class="
                  selectedArtist === name
                    ? 'bg-white/10 text-white'
                    : 'text-muted hover:bg-white/5 hover:text-white'
                "
                @click="selectArtist(name)"
              >
                <span class="truncate">{{ name }}</span>
              </button>
            </div>
          </section>
        </div>

        <DownloadForm
          ref="downloadForm"
          :library-tracks="tracks"
          :current-track="currentTrack"
          @download-completed="loadLibrary"
        />
      </aside>

      <main class="min-w-0 flex-1 overflow-y-auto">
        <header class="sticky top-0 z-10 flex items-center gap-2 border-b border-white/5 bg-canvas/80 px-2 py-4 backdrop-blur sm:gap-4 sm:px-6">
          <input
            :value="searchQuery"
            type="search"
            aria-label="Search songs, albums, artists"
            placeholder="Search songs, albums, artists"
            class="min-w-0 w-full max-w-xl rounded-full border border-white/10 bg-panel px-4 py-2 text-sm placeholder:text-muted focus:border-accent focus:outline-none"
            @input="onSearchInput"
          />
          <NotificationBell class="ml-auto" @open-artist="openArtistPreview" />
        </header>
        <div class="px-5 pb-8 pt-0 sm:px-8">
          <p v-if="error" class="rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-300">{{ error }}</p>
          <p v-else-if="loading" class="text-sm text-muted">Loading…</p>
          <template v-else>
            <Library
              v-if="currentView === 'home'"
              :tracks="tracks"
              :playlists="playlists"
              :current-track="currentTrack"
              :shuffle="shuffle"
              @select-track="playTrack"
              @play-all="playAllLibrary"
              @shuffle-all="shuffleLibrary"
              @add-to-playlist="addTrackToPlaylist"
              @new-playlist="addTrackToNewPlaylist"
            />
            <Library
              v-else-if="currentView === 'liked'"
              :tracks="likedTracks"
              :playlists="playlists"
              :current-track="currentTrack"
              :shuffle="shuffle"
              eyebrow="Your favorites"
              heading="Liked Songs"
              empty-text="No liked songs yet. Tap the heart on a track."
              @select-track="playLiked"
              @play-all="playAllLiked"
              @shuffle-all="shuffleLiked"
              @add-to-playlist="addTrackToPlaylist"
              @new-playlist="addTrackToNewPlaylist"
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
              :playlists="playlists"
              :current-track="currentTrack"
              @select-artist="selectArtist"
              @select-album="openSearchAlbum"
              @select-track="playSearchTrack"
              @add-to-playlist="addTrackToPlaylist"
              @new-playlist="addTrackToNewPlaylist"
            />
            <template v-else-if="currentView === 'playlist'">
              <PlaylistView
                v-if="selectedPlaylist"
                :playlist="selectedPlaylist"
                :current-track="currentTrack"
                :shuffle="shuffle"
                @select-track="playPlaylistTrack"
                @play-playlist="playPlaylist"
                @shuffle-playlist="shufflePlaylist"
                @rename="renamePlaylist"
                @remove-track="removePlaylistTrack"
                @move-track="movePlaylistTrack"
              />
              <p v-else class="text-sm text-muted">Loading…</p>
            </template>
            <AlbumView
              v-else
              :artist="selectedArtist"
              :album="selectedAlbum"
              :tracks="albumTracks"
              :playlists="playlists"
              :current-track="currentTrack"
              :shuffle="shuffle"
              @back="backToAlbums"
              @select-track="playAlbumTrack"
              @play-album="playAlbum"
              @shuffle-album="shuffleAlbum"
              @add-to-playlist="addTrackToPlaylist"
              @new-playlist="addTrackToNewPlaylist"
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
      @timeupdate="onTimeUpdate"
      @open-detail="openDetailForCurrent"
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

    <SongDetailModal
      v-if="detailOpen && currentTrack"
      :track="currentTrack"
      :playlists="playlists"
      :current-time="currentTime"
      @close="closeDetail"
      @seek="seekTrack"
      @select-artist="selectArtistFromDetail"
      @select-album="selectAlbumFromDetail"
      @toggle-queue="toggleQueue"
      @add-to-playlist="addTrackToPlaylist"
      @new-playlist="addTrackToNewPlaylist"
      @metadata-updated="loadLibrary"
    />
  </div>
</template>
