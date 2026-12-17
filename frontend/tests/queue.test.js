import assert from 'node:assert/strict'
import test from 'node:test'
import { nextIndex, previousIndex, shuffleWithFirst } from '../src/queue.js'

test('nextIndex advances and respects repeat all', () => {
  assert.equal(nextIndex(0, 3, 'off'), 1)
  assert.equal(nextIndex(1, 3, 'off'), 2)
  assert.equal(nextIndex(2, 3, 'off'), 2)
  assert.equal(nextIndex(2, 3, 'all'), 0)
  assert.equal(nextIndex(0, 1, 'all'), 0)
  assert.equal(nextIndex(0, 1, 'one'), 0)
  assert.equal(nextIndex(-1, 3, 'all'), -1)
})

test('previousIndex moves back and wraps with repeat all', () => {
  assert.equal(previousIndex(1, 3, 'off'), 0)
  assert.equal(previousIndex(0, 3, 'off'), 0)
  assert.equal(previousIndex(0, 3, 'all'), 2)
  assert.equal(previousIndex(0, 1, 'all'), 0)
  assert.equal(previousIndex(-1, 3, 'all'), -1)
})

test('shuffleWithFirst keeps every track and puts the current one first', () => {
  const queue = [{ id: 'a' }, { id: 'b' }, { id: 'c' }, { id: 'd' }]

  for (let i = 0; i < 20; i += 1) {
    const result = shuffleWithFirst(queue, 'c')
    assert.equal(result.length, queue.length)
    assert.equal(result[0].id, 'c')
    assert.deepEqual(
      [...result].map((track) => track.id).sort(),
      ['a', 'b', 'c', 'd'],
    )
  }
})
