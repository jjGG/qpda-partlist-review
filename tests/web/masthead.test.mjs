import { test } from 'node:test'
import assert from 'node:assert/strict'
import { CHECKLIST, TOOL_CARDS, mastheadPicture } from '../../viewer/src/qpdac/render/masthead.ts'

test('the masthead picture is decorative: hidden from assistive technology and wordless', () => {
  const markup = mastheadPicture().strings.join('')
  assert.match(markup, /aria-hidden="true"/)
  assert.doesNotMatch(markup, /<text|<title|<desc/)
})

test('the masthead picture ranks its tool cards best first and ticks some standards, not all', () => {
  const shares = TOOL_CARDS.map(([share]) => share)
  assert.deepEqual(shares, [...shares].sort((a, b) => b - a))
  assert.ok(shares.every(share => share > 0 && share <= 1))
  const ticked = CHECKLIST.map(([, isTicked]) => isTicked)
  assert.ok(ticked.includes(true) && ticked.includes(false))
})
