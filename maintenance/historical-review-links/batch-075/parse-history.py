"""Rebuild the JRA histories from captured desktop profile HTML."""
import argparse
import datetime
import json
import re
from pathlib import Path
from lxml import html

def official_history(raw, url, captured_at):
    page = html.fromstring(raw.decode('cp932', errors='strict'))
    headings = page.xpath('//h1//span[@class="txt" and span[@class="name_en"]]')
    tables = page.xpath('//div[@class="race_detail"]/table[thead/tr/th[1][normalize-space(.)="年月日"]]')
    if len(headings) != 1 or len(tables) != 1:
        raise ValueError('Expected one profile heading and one complete race table')
    heading = headings[0]
    name_en = heading.xpath('./span[@class="name_en"]')[0]
    japanese_name = (name_en.getprevious().tail or '').strip()
    table = tables[0]
    titles = [el.text_content().strip() for el in table.xpath('./thead/tr/th')]
    if titles[:8] != ['年月日', '場', 'レース名', '距離', '馬場', '頭数', '人気', '着順']:
        raise ValueError('Unexpected race table columns')
    races = []
    for row in table.xpath('./tbody/tr'):
        cells = [el.text_content().strip() for el in row.xpath('./td')]
        if len(cells) != len(titles):
            raise ValueError('Unexpected race row width')
        parts = re.fullmatch(r'(20\d{2})年(\d{1,2})月(\d{1,2})日', cells[0])
        if not parts:
            raise ValueError('Unexpected race date')
        y, m, d = map(int, parts.groups())
        datetime.date(y, m, d)
        finish = int(cells[7]) if cells[7].isdecimal() else None
        race_name = row.xpath('./td[3]')[0]
        label = ''.join(race_name.xpath('.//text()')).strip()
        races.append(dict(date=f'{y}/{m}/{d}', venue=cells[1], name=label,
                          track=cells[3], going=cells[4],
                          fieldSize=int(cells[5]) if cells[5].isdecimal() else None,
                          finish=finish, status='' if finish else cells[7]))
    complete = bool(races) and len({(r['date'], r['venue']) for r in races}) == len(races)
    if not japanese_name or not complete:
        raise ValueError('Missing name or history not uniquely keyed by date and venue')
    return dict(name=japanese_name, url=url, complete=True, retrievedAt=captured_at, races=races)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('workdir', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    urls = json.loads((args.workdir/'urls.json').read_text())
    captured = (args.workdir/'captured-at.txt').read_text().strip()
    histories, holds = [], []
    for name, url in urls.items():
        file = args.workdir/'raw'/f'{name}.html'
        try:
            profile = official_history(file.read_bytes(), url, captured)
        except (ValueError, OSError, UnicodeError) as error:
            holds.append(dict(horseName=name, url=url, reason=str(error)))
            continue
        if profile['name'] != name:
            holds.append(dict(horseName=name, officialName=profile['name'], url=url,
                              reason='公式プロフィールとアプリの馬名が一致しない'))
            continue
        histories.append(profile)
    args.output.write_text(json.dumps(histories, ensure_ascii=False, indent=2)+'\n')
    (args.workdir/'profile-holds.json').write_text(json.dumps(holds, ensure_ascii=False, indent=2)+'\n')
    print(len(histories), 'profiles, holds:', holds)
