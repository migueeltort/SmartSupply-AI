import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'

const files = readdirSync('dist/assets').filter(name => name.endsWith('.js'))
const entry = files.find(name => name.startsWith('index-'))
assert.ok(entry && files.some(name => name.startsWith('charts-')), 'Expected a separate chart module')
let total = 0, compressed = 0
for (const name of files) {
  const data = readFileSync('dist/assets/' + name)
  const gzip = gzipSync(data).length
  assert.ok(data.length < 500000, name + ' exceeds the chunk budget')
  if (name === entry) assert.ok(gzip < 100000, 'Entry gzip budget exceeded')
  total += data.length
  compressed += gzip
}
console.log({ total, compressed })

function luminance(hex) {
  return [...Buffer.from(hex, 'hex')].reduce((sum, byte, index) => {
    const v = byte / 255
    return sum + [0.2126, 0.7152, 0.0722][index] * (v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
  }, 0)
}
const css = readFileSync('src/styles.css', 'utf8')
const card = css.match(/--card: #([\da-f]{6})/)[1]
for (const [pattern, threshold] of [
  [/--ink: #([\da-f]{6})/, 4.5], [/--muted: #([\da-f]{6})/, 4.5],
  [/--mint: #([\da-f]{6})/, 4.5], [/outline: 3px solid #([\da-f]{6})/, 3],
  [/button,input,select,.primary { border: 1px solid #([\da-f]{6})/, 3]
]) {
  const color = css.match(pattern)[1]
  const ratio = (luminance(color) + .05) / (luminance(card) + .05)
  console.log(color, card, ratio.toFixed(2))
  assert.ok(ratio >= threshold)
}
