// node tools/notion-raceday.mjs keiba-data.json [YYYY-MM-DD] > day.md
// Local conversion only. No database, network or credentials required.
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
const data = JSON.parse(readFileSync(process.argv[2], 'utf8'))
const dates = data.raceDays.map(d => d.id).filter(id => /^day-\d{4}-\d\d-\d\d$/.test(id))
const id = process.argv[3] ? 'day-' + process.argv[3] : dates.sort().at(-1)
const matches = data.raceDays.filter(d => d.id === id)
assert(id && matches.length === 1, '開催日が不明または重複')
const day = matches[0]
const seen = new Set()
const lines = []
let count = 0
function clean(value) {
  return String(value ?? '').replace(/[\r\n\t]+/g,' ').replace(/[<>\\*_$~\[\]`|]/g, c => '\\' + c)
}
for (const venue of day.venues) {
  lines.push('## ' + clean(venue.name) + '（' + venue.races.length + 'レース）')
  for (const race of [...venue.races].sort((a,b) => a.r-b.r)) {
    const key = venue.name + '/' + Number(race.r)
    assert(venue.name && Number.isInteger(+race.r) && +race.r > 0 && !seen.has(key), key)
    seen.add(key)
    const horses = [...(race.horses || [])].sort((a,b) => a.num-b.num)
    const numbers = horses.map(h => +h.num)
    assert(numbers.every(n => Number.isInteger(n) && n > 0) && new Set(numbers).size === numbers.length, key)
    count += horses.length
    lines.push('<details>\n<summary>' + race.r + 'R　' + clean(race.name) + '　' + clean(race.track) + '　' + horses.length + '頭</summary>')
    const entries = []
    for (const h of horses) {
      assert(h.name, key)
      entries.push(clean(h.frame || '未定') + '枠 ' + h.num + '番　' + clean(h.name))
    }
    lines.push(entries.join('<br>') || '出走馬未登録', '</details>')
  }
}
assert(seen.size > 0)
const stamp = new Date(data.exportedAt).toLocaleString('ja-JP',{timeZone:'Asia/Tokyo'})
console.log([day.id.slice(4) + '　' + day.venues.length + '場・' + seen.size + 'レース・延べ' + count + '頭',
  '競馬アプリのJSON出力日時　' + stamp + '（日本時間）',
  'レース名を開くと枠番・馬番・馬名を確認できます。', ...lines].join('\n'))
