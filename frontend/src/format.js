export function formatTime(seconds, fallback = '--:--') {
  if (!Number.isFinite(seconds) || seconds < 0) return fallback

  const total = Math.floor(seconds)
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}
