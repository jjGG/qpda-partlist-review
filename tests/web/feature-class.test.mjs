import assert from 'node:assert/strict'
import { test } from 'node:test'
import { cautionPosition } from '../../viewer/src/qpdac/render/feature-class.ts'

const windowSize = { innerWidth: 800, innerHeight: 600 }
const tip = { width: 320, height: 96 }

test('a caution opens below the feature, moving above it near the bottom edge', () => {
  assert.deepEqual(cautionPosition({ left: 24, right: 80, top: 120, bottom: 140 }, tip, windowSize), { left: 24, top: 140 })
  assert.deepEqual(cautionPosition({ left: 24, right: 80, top: 540, bottom: 560 }, tip, windowSize), { left: 24, top: 444 })
})

test('a caution stays readable at either side of a horizontally scrolled table', () => {
  assert.equal(cautionPosition({ left: -20, right: 40, top: 120, bottom: 140 }, tip, windowSize).left, 8)
  assert.equal(cautionPosition({ left: 740, right: 800, top: 120, bottom: 140 }, tip, windowSize).left, 472)
})

test('a long explanation leaves the target clickable, even on a narrow screen', () => {
  const long = { width: 320, height: 410 }
  const anchor = { left: 120, right: 226, top: 320, bottom: 350 }
  assert.deepEqual(cautionPosition(anchor, long, windowSize), { left: 226, top: 182 })
  assert.deepEqual(cautionPosition({ ...anchor, left: 500, right: 610 }, long, windowSize), { left: 180, top: 182 })
  const narrow = { innerWidth: 360, innerHeight: 600 }
  assert.deepEqual(cautionPosition(anchor, long, narrow), { left: 32, top: 8, maxHeight: 312 })
  assert.deepEqual(cautionPosition({ ...anchor, top: 230, bottom: 260 }, long, narrow), { left: 32, top: 260, maxHeight: 332 })
})
