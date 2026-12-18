<script setup>
import { computed } from 'vue'

const props = defineProps({
  name: { type: String, required: true },
})

const FILLED = new Set([
  'play',
  'pause',
  'previous',
  'next',
  'queue',
  'plus',
  'list-plus',
  'refresh',
])
const filled = computed(() => FILLED.has(props.name))
</script>

<template>
  <svg
    viewBox="0 0 24 24"
    :fill="filled ? 'currentColor' : 'none'"
    :stroke="filled ? 'none' : 'currentColor'"
    :stroke-width="filled ? undefined : 1.8"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
    focusable="false"
  >
    <path v-if="name === 'play'" d="M8 5v14l11-7z" />
    <path v-else-if="name === 'pause'" d="M7 5h4v14H7zM13 5h4v14h-4z" />
    <path v-else-if="name === 'previous'" d="M6 6h2v12H6zm3.5 6 8.5 6V6z" />
    <path v-else-if="name === 'next'" d="M6 18l8.5-6L6 6v12zM16 6v12h2V6h-2z" />
    <path
      v-else-if="name === 'queue'"
      d="M15 6H3v2h12V6zm0 4H3v2h12v-2zM3 16h8v-2H3v2zm14 0V6h-2v10h2zm-5 0a3 3 0 1 0 6 0 3 3 0 0 0-6 0z"
    />
    <path v-else-if="name === 'plus'" d="M11 5h2v6h6v2h-6v6h-2v-6H5v-2h6V5z" />
    <path
      v-else-if="name === 'list-plus'"
      d="M3 6h11v2H3V6zm0 5h11v2H3v-2zm0 5h7v2H3v-2zm14-6h2v3h3v2h-3v3h-2v-3h-3v-2h3v-3z"
    />
    <path v-else-if="name === 'refresh'" d="M12 5V2L7 6l5 4V7a5 5 0 1 1-5 5H5a7 7 0 1 0 7-7z" />
    <template v-else-if="name === 'note'">
      <path d="M9 18V5l12-2v13" />
      <circle cx="6" cy="18" r="3" />
      <circle cx="18" cy="16" r="3" />
    </template>
    <path v-else-if="name === 'arrow-left'" d="M19 12H5M12 19l-7-7 7-7" />
    <path v-else-if="name === 'close'" d="M6 6l12 12M18 6L6 18" />
    <path v-else-if="name === 'chevron-up'" d="M6 15l6-6 6 6" />
    <path v-else-if="name === 'chevron-down'" d="M6 9l6 6 6-6" />
    <path v-else-if="name === 'check'" d="M20 6 9 17l-5-5" />
  </svg>
</template>
