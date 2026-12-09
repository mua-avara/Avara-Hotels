#!/usr/bin/env node
// Brings the website texts published in AVARA OS (Website texts in the staff console) into this
// site: index.html and the translation dictionary (DICT) in js/main.js.
//
// The site stays static: texts are copied in here and reviewed as a pull request, so the live
// site never depends on AVARA OS being reachable.
//
// Usage:
//   node tools/pull-texts.mjs                 fetch from AVARA OS (AVARA_OS_URL, AVARA_OS_KEY)
//   node tools/pull-texts.mjs --from rows.json   use a saved answer instead (for testing)
//   --summary out.md                          also write a short summary for the pull request
//
// tools/site-texts.json records the texts as last brought in. It is how the script knows which
// English text on the page to replace when the English is changed in AVARA OS.
import { readFileSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const SITE = process.env.AVARA_OS_SITE || 'avara-sands'
const LANGS = ['de', 'zh', 'ru', 'it']
const arg = (name) => {
  const i = process.argv.indexOf(name)
  return i > 0 ? process.argv[i + 1] : null
}

async function fetchRows() {
  const from = arg('--from')
  if (from) return JSON.parse(readFileSync(from, 'utf8'))
  const url = process.env.AVARA_OS_URL
  const key = process.env.AVARA_OS_KEY
  if (!url || !key) throw new Error('Set AVARA_OS_URL and AVARA_OS_KEY, or pass --from <file>.')
  const res = await fetch(`${url}/rest/v1/rpc/cms_published_texts`, {
    method: 'POST',
    headers: { apikey: key, 'Content-Type': 'application/json' },
    body: JSON.stringify({ site: SITE }),
  })
  if (!res.ok) throw new Error(`AVARA OS answered ${res.status}: ${await res.text()}`)
  return res.json()
}

const read = (f) => readFileSync(join(ROOT, f), 'utf8')
const write = (f, s) => writeFileSync(join(ROOT, f), s)
const strip = (s) => s.replace(/<[^>]+>/g, '')
const escape = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
const count = (hay, needle) => hay.split(needle).length - 1

const rows = await fetchRows()
if (!Array.isArray(rows) || rows.length === 0) throw new Error('AVARA OS returned no texts.')
const remote = {}
for (const r of rows) (remote[r.key] ??= {})[r.language] = r.body

const snapPath = 'tools/site-texts.json'
const snap = JSON.parse(read(snapPath))
let html = read('index.html')
let js = read('js/main.js')
const m = js.match(/var DICT=(\{.*?\});\n/s)
if (!m) throw new Error('DICT not found in js/main.js')
const DICT = JSON.parse(m[1])
// Code outside the dictionary shows some texts itself (form messages, buttons).
let [before, after] = [js.slice(0, m.index), js.slice(m.index + m[0].length)]

const changed = []
const skipped = []
const notOnSite = []

// Replace an English text everywhere it shows: page text, attributes and quoted strings in code.
function replaceEnglish(oldEn, newEn) {
  let n = 0
  // Only whole texts: an element's whole text or a whole attribute value, never part of a longer text.
  const re = (t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  for (const [o, w] of new Map([
    [oldEn, newEn],
    [escape(oldEn), escape(newEn)],
  ])) {
    html = html.replace(new RegExp(`(>\\s*)${re(o)}(\\s*<)|(=")${re(o)}(")`, 'g'), (_, a, b, c, d) => {
      n++
      return a !== undefined ? a + w + b : c + w + d
    })
  }
  for (const q of ["'", '"']) {
    const a = q + oldEn + q
    n += count(before, a) + count(after, a)
    before = before.split(a).join(q + newEn + q)
    after = after.split(a).join(q + newEn + q)
  }
  return n
}

for (const [key, now] of Object.entries(remote)) {
  const was = snap.texts[key]
  if (!was) {
    notOnSite.push(key)
    continue
  }
  if (!now.en) {
    skipped.push(`${key}: no published English`)
    continue
  }
  const dict = DICT[was.dict]
  const oldLabel = was.dict === 'h' ? strip(was.en) : was.en
  const newLabel = was.dict === 'h' ? strip(now.en) : now.en
  const what = []
  if (now.en !== was.en) {
    // The same English can belong to more than one text; change it only if they all agree.
    const label = (k, en) => (snap.texts[k].dict === 'h' ? strip(en) : en)
    const twins = Object.keys(snap.texts).filter(
      (k) => k !== key && label(k, snap.texts[k].en) === oldLabel,
    )
    if (twins.some((k) => remote[k]?.en && label(k, remote[k].en) !== newLabel)) {
      skipped.push(`${key}: its English is shared with ${twins.join(', ')}`)
      continue
    }
    const n =
      replaceEnglish(was.en, now.en) + (oldLabel !== was.en ? replaceEnglish(oldLabel, newLabel) : 0)
    if (n === 0) {
      skipped.push(`${key}: "${was.en}" was not found on the page`)
      continue
    }
    for (const l of LANGS) {
      if (dict[l] && oldLabel in dict[l] && oldLabel !== newLabel) {
        dict[l][newLabel] = dict[l][oldLabel]
        delete dict[l][oldLabel]
      }
    }
    what.push('English')
  }
  for (const l of LANGS) {
    if (now[l] == null || now[l] === was[l]) continue
    ;(dict[l] ??= {})[newLabel] = now[l]
    what.push(l.toUpperCase())
  }
  if (what.length) {
    changed.push(`${key}: ${what.join(', ')}`)
    snap.texts[key] = { dict: was.dict, en: now.en, ...Object.fromEntries(LANGS.map((l) => [l, now[l] ?? was[l]])) }
  }
}

if (changed.length) {
  js = before + `var DICT=${JSON.stringify(DICT)};\n` + after
  write('js/main.js', js)
  // Same stamp as tools/bust.sh, so browsers fetch the new script at once.
  const h = createHash('sha1').update(js).digest('hex').slice(0, 8)
  html = html.replace(/js\/main\.js(\?v=[0-9a-f]+)?"/g, `js/main.js?v=${h}"`)
  write('index.html', html)
  write(snapPath, JSON.stringify(snap, null, 1) + '\n')
}

const lines = [
  changed.length
    ? `${changed.length} text${changed.length === 1 ? '' : 's'} changed in AVARA OS:`
    : 'No text changes in AVARA OS.',
  ...changed.map((c) => `- ${c}`),
]
if (skipped.length) lines.push('', 'Not brought in (needs a person to look):', ...skipped.map((s) => `- ${s}`))
if (notOnSite.length)
  lines.push('', `${notOnSite.length} new text(s) in AVARA OS have no place on the page yet:`, ...notOnSite.map((k) => `- ${k}`))
const summary = lines.join('\n')
console.log(summary)
if (arg('--summary')) writeFileSync(arg('--summary'), summary + '\n')
