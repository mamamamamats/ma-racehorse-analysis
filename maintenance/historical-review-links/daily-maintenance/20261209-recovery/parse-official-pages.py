"""Reproduce collector input from archived official HTML using only Python stdlib.

Usage: python parse-official-pages.py RAW_DIRECTORY OUTPUT_DIRECTORY
RAW_DIRECTORY/fetches.json lists key, horseName, url and capturedAt.
Every HTML table cell is retained, including empty popularity cells.
"""
import gzip
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self.tables = []
        self.heading = None
        self.table = None
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == 'h1':
            self.heading = []
        elif tag == 'table':
            assert self.table is None, 'Unexpected nested table'
            self.table = []
        elif tag == 'tr' and self.table is not None:
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.heading is not None:
            self.heading.append(data)
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == 'h1' and self.heading is not None:
            self.headings.append(' '.join(' '.join(self.heading).split()))
            self.heading = None
        elif tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(' '.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == 'table' and self.table is not None:
            self.tables.append(self.table)
            self.table = None


rawdir, outdir = map(Path, sys.argv[1:])
(outdir / 'sources').mkdir(parents=True, exist_ok=True)
manifest = []
urls = {}
for item in json.loads((rawdir / 'fetches.json').read_text()):
    raw = (rawdir / (item['key'] + '.html')).read_bytes()
    page = Page()
    page.feed(raw.decode('cp932', errors='strict'))
    heading = next(x for x in page.headings if x.startswith('競走馬情報 '))
    assert re.match('競走馬情報 ' + re.escape(item['horseName']) + r'\s+[A-Za-z]', heading), heading
    tables = [t for t in page.tables if t and t[0][:3] == ['年月日', '場', 'レース名']]
    assert len(tables) == 1
    table = tables[0]
    assert len(table[0]) == 14
    events = []
    for row in table[1:]:
        assert len(row) == 14 and re.fullmatch(r'20\d{2}年\d+月\d+日', row[0]), row
        if not row[5].isdigit():
            assert row[2] in ('JRAへ転入', 'JRAから転出', 'JRAより転出', '登録抹消') and not row[3], row
            events.append(row)
    table = [table[0], *(r for r in table[1:] if r not in events)]
    # JRA flat + jumps appearance totals must account for every displayed history row.
    totals = [int(t[1][4]) for t in page.tables if len(t) == 2 and t[0][:4] == ['1着', '2着', '3着', '4着以下']]
    nonstarts = [r for r in table[1:] if r[7] in ('除外', '取消')]
    assert len(totals) == 2 and sum(totals) + len(nonstarts) == len(table) - 1, (totals, len(table))
    lines = [heading, ' | '.join(table[0]), *(' | '.join(r) for r in table[1:]), '## 出走・出馬投票履歴']
    text = item['url'] + '\nTotal lines: ' + str(len(lines)) + '\n' + '\n'.join('L' + str(i) + ': ' + line for i, line in enumerate(lines))
    (outdir / 'sources' / (item['key'] + '.json')).write_text(json.dumps({'content': [{'type': 'text', 'text': text}]}, ensure_ascii=False, indent=2) + '\n')
    (outdir / (item['key'] + '.html.gz')).write_bytes(gzip.compress(raw, mtime=0))
    (outdir / (item['key'] + '.headers.gz')).write_bytes(gzip.compress((rawdir / (item['key'] + '.headers')).read_bytes(), mtime=0))
    urls[item['horseName']] = item['url']
    manifest.append({**item, 'encoding': 'cp932', 'htmlSha256': hashlib.sha256(raw).hexdigest(), 'historyRows': len(table) - 1, 'officialAppearanceCount': sum(totals), 'nonStartingRows': len(nonstarts), 'nonRaceEvents': events, 'completeTableValidated': True, 'horseHeading': heading})
(outdir / 'profile-urls.json').write_text(json.dumps(urls, ensure_ascii=False, indent=2) + '\n')
(outdir / 'sources-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(manifest, ensure_ascii=False))
