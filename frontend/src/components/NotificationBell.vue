<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import Icon from './Icon.vue'

const emit = defineEmits(['open-artist'])

const TYPE_ICONS = {
  search_done: 'search',
  search_error: 'alert',
  download_done: 'download',
  download_error: 'alert',
}

const notifications = ref([])
const unread = ref(0)
const open = ref(false)
const toast = ref(null)
const error = ref('')
const root = ref(null)
const trigger = ref(null)

const knownIds = new Set()
let initialized = false
let pollTimer = null
let toastTimer = null

const hasUnread = computed(() => unread.value > 0)

function iconFor(notification) {
  return TYPE_ICONS[notification.type] ?? 'bell'
}

function relativeTime(createdAt) {
  if (!createdAt) return ''

  const seconds = Math.max(0, Math.floor(Date.now() / 1000 - createdAt))
  if (seconds < 60) return 'adesso'

  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes} min fa`

  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} h fa`

  const days = Math.floor(hours / 24)
  if (days < 7) return `${days} g fa`

  return new Date(createdAt * 1000).toLocaleDateString('it-IT', {
    day: 'numeric',
    month: 'short',
  })
}

function dismissToast() {
  if (toastTimer) {
    clearTimeout(toastTimer)
    toastTimer = null
  }
  toast.value = null
}

function showToast(notification) {
  dismissToast()
  toast.value = notification
  toastTimer = setTimeout(dismissToast, 8000)
}

async function fetchNotifications({ notify = true } = {}) {
  try {
    const response = await fetch('/api/notifications')
    if (!response.ok) throw new Error(`HTTP ${response.status}`)

    const data = await response.json()
    const items = data.notifications ?? []
    const fresh = initialized
      ? items.filter((item) => !item.read_at && !knownIds.has(item.id))
      : []

    notifications.value = items
    unread.value = Number(data.unread ?? 0)
    error.value = ''
    items.forEach((item) => knownIds.add(item.id))

    if (notify && fresh.length) showToast(fresh[0])
    initialized = true
  } catch (err) {
    error.value = 'Impossibile caricare le notifiche.'
  }
}

function ensurePolling() {
  if (pollTimer) return

  pollTimer = setInterval(() => {
    if (document.visibilityState === 'visible') fetchNotifications()
  }, 5000)
}

function closeMenu(returnFocus = true) {
  open.value = false
  if (returnFocus) nextTick(() => trigger.value?.focus())
}

function toggleMenu() {
  open.value = !open.value
}

async function markRead(notification) {
  if (!notification || notification.read_at) return

  notification.read_at = Math.floor(Date.now() / 1000)
  unread.value = Math.max(0, unread.value - 1)

  try {
    const response = await fetch(`/api/notifications/${notification.id}/read`, {
      method: 'POST',
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
  } catch {
    await fetchNotifications({ notify: false })
  }
}

async function markAllRead() {
  try {
    const response = await fetch('/api/notifications/read-all', {
      method: 'POST',
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)

    const now = Math.floor(Date.now() / 1000)
    notifications.value = notifications.value.map((item) => ({
      ...item,
      read_at: item.read_at ?? now,
    }))
    unread.value = 0
  } catch {
    error.value = 'Impossibile aggiornare le notifiche.'
  }
}

async function activate(notification) {
  if (!notification) return

  closeMenu(true)
  await markRead(notification)

  if (notification.type === 'search_done' && notification.artist) {
    emit('open-artist', notification.artist)
  }
}

async function openToast() {
  const notification = toast.value
  dismissToast()
  await activate(notification)
}

function onKeydown(event) {
  if (event.key !== 'Escape') return

  if (open.value) {
    closeMenu(true)
  } else if (toast.value) {
    dismissToast()
  }
}

function onPointerDown(event) {
  if (open.value && root.value && !root.value.contains(event.target)) {
    closeMenu(true)
  }
}

function onVisibilityChange() {
  if (document.visibilityState === 'visible') fetchNotifications()
}

onMounted(() => {
  fetchNotifications()
  ensurePolling()
  document.addEventListener('keydown', onKeydown)
  document.addEventListener('pointerdown', onPointerDown)
  document.addEventListener('visibilitychange', onVisibilityChange)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
  dismissToast()
  document.removeEventListener('keydown', onKeydown)
  document.removeEventListener('pointerdown', onPointerDown)
  document.removeEventListener('visibilitychange', onVisibilityChange)
})
</script>

<template>
  <div ref="root" class="relative shrink-0">
    <button
      ref="trigger"
      type="button"
      class="hit-target relative inline-flex items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-ring"
      :class="open ? 'bg-white/10 text-white' : ''"
      aria-label="Notifications"
      aria-haspopup="menu"
      :aria-expanded="open"
      @click="toggleMenu"
    >
      <Icon name="bell" class="h-5 w-5" />
      <span
        v-if="hasUnread"
        class="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-semibold tabular-nums text-black"
        aria-hidden="true"
      >
        {{ unread > 99 ? '99+' : unread }}
      </span>
    </button>

    <div
      v-if="open"
      role="menu"
      aria-label="Notifications"
      class="absolute right-0 z-50 mt-2 w-80 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-white/10 bg-panel"
    >
      <div class="flex items-center justify-between gap-3 border-b border-white/10 px-3 py-2.5">
        <p class="text-xs font-semibold uppercase tracking-[0.2em] text-muted">Notifiche</p>
        <button
          v-if="hasUnread"
          type="button"
          role="menuitem"
          class="rounded-md px-2 py-1 text-xs font-medium text-accent transition hover:bg-white/5 hover:text-accent-hover focus-ring"
          @click="markAllRead"
        >
          Mark all as read
        </button>
      </div>

      <p v-if="error" class="px-3 py-2 text-xs text-red-300">{{ error }}</p>

      <div class="max-h-96 overflow-y-auto">
        <p v-if="!notifications.length" class="px-3 py-6 text-center text-sm text-muted">
          Nessuna notifica
        </p>

        <template v-else>
          <button
            v-for="notification in notifications"
            :key="notification.id"
            type="button"
            role="menuitem"
            class="flex w-full items-start gap-3 border-b border-white/5 px-3 py-3 text-left transition last:border-b-0 hover:bg-white/10 focus-ring"
            :class="notification.read_at ? '' : 'bg-white/5'"
            @click="activate(notification)"
          >
            <span
              class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white/5 text-muted"
              aria-hidden="true"
            >
              <Icon :name="iconFor(notification)" class="h-4 w-4" />
            </span>
            <span class="min-w-0 flex-1">
              <span class="flex items-start gap-2">
                <span class="min-w-0 flex-1 text-sm font-medium leading-5">
                  {{ notification.title }}
                </span>
                <span
                  v-if="!notification.read_at"
                  class="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-accent"
                  role="img"
                  aria-label="Unread"
                />
              </span>
              <span v-if="notification.body" class="mt-0.5 block line-clamp-2 text-xs leading-5 text-muted">
                {{ notification.body }}
              </span>
              <span class="mt-1 block text-[11px] tabular-nums text-muted">
                {{ relativeTime(notification.created_at) }}
              </span>
            </span>
          </button>
        </template>
      </div>
    </div>

    <Teleport to="body">
      <div
        v-if="toast"
        role="status"
        class="fixed bottom-28 right-4 z-40 w-80 max-w-[calc(100vw-2rem)] rounded-xl border border-white/10 bg-panel p-3"
      >
        <div class="flex items-start gap-3">
          <span
            class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white/5 text-muted"
            aria-hidden="true"
          >
            <Icon :name="iconFor(toast)" class="h-4 w-4" />
          </span>
          <div class="min-w-0 flex-1">
            <p class="text-sm font-medium leading-5">{{ toast.title }}</p>
            <p v-if="toast.body" class="mt-0.5 line-clamp-2 text-xs leading-5 text-muted">
              {{ toast.body }}
            </p>
            <button
              v-if="toast.type === 'search_done'"
              type="button"
              class="mt-2 rounded-md text-xs font-semibold text-accent transition hover:text-accent-hover focus-ring"
              @click="openToast"
            >
              Apri
            </button>
          </div>
          <button
            type="button"
            class="hit-target inline-flex shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-white/10 hover:text-white focus-ring"
            aria-label="Dismiss notification"
            @click="dismissToast"
          >
            <Icon name="close" class="h-4 w-4" />
          </button>
        </div>
      </div>
    </Teleport>
  </div>
</template>
