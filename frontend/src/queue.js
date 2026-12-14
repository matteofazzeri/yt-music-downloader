export function nextIndex(current, length, repeat) {
  if (current < 0 || length < 1) return current
  if (current < length - 1) return current + 1
  if (repeat === 'all' && length > 1) return 0
  return current
}

export function previousIndex(current, length, repeat) {
  if (current < 0 || length < 1) return current
  if (current > 0) return current - 1
  if (repeat === 'all' && length > 1) return length - 1
  return current
}

export function shuffleWithFirst(list, id) {
  const result = [...list]

  for (let i = result.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[result[i], result[j]] = [result[j], result[i]]
  }

  const index = result.findIndex((item) => item.id === id)
  if (index > 0) {
    ;[result[0], result[index]] = [result[index], result[0]]
  }

  return result
}
