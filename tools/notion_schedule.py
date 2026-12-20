"""今週のレース → 開催日Markdown ZIP (Python 3.9+)
Notionの読み取り専用インテグレーションに「今週のレース」を共有し、
python3 tools/notion_schedule.py を実行。トークンは非表示で入力する。
生成したZIPをアプリの .md / .zip 取込欄へ。取込時は通常のDB保存が走る。
対象は直下の日付子ページ、場名見出し、その下の「1R レース名」。
同じ場・番号・名前で照合するため、改名前のデータは事前に確認すること。
"""
import datetime
import getpass
import json
import os
import re
import time
import urllib.parse
import urllib.request
import zipfile

ROOT = "17c814ebf36980d292c6ce9b715fe28f"
VENUES = "中山 東京 京都 阪神 中京 新潟 福島 函館 札幌 小倉".split()


def children(page, token):
    params = {"page_size": 100}
    while True:
        time.sleep(0.36)
        url = f"https://api.notion.com/v1/blocks/{page}/children?"
        req = urllib.request.Request(url + urllib.parse.urlencode(params), headers={
            "Authorization": "Bearer " + token, "Notion-Version": "2025-09-03"})
        with urllib.request.urlopen(req, timeout=30) as res:
            data = json.load(res)
        for block in data["results"]:
            kind = block["type"]
            body = block[kind]
            title = body.get("title") or "".join(
                t["plain_text"] for t in body.get("rich_text", []))
            yield kind, title.strip(), block["id"], block["has_children"]
        if not data["has_more"]:
            return
        params["start_cursor"] = data["next_cursor"]


def schedule(read):
    files = {}
    for kind, title, page, _ in read(ROOT):
        date = re.match(r"^(\d{4})[/ 年.-](\d{1,2})[/ 月.-](\d{1,2})(?!\d)", title)
        if kind != "child_page" or not date:
            continue
        day = datetime.date(*map(int, date.groups()))
        filename = f"{day:%Y %m %d}.md"
        if filename in files:
            raise ValueError(f"開催日重複 {day}")
        weekday = "月火水木金土日"[day.weekday()]
        lines = [f"# {day.year}/{day.month}/{day.day} ({weekday})"]
        seen = set()

        def collect(parent, venue=None):
            for typ, name, uid, nested in read(parent):
                if name in VENUES:
                    venue = name
                elif typ.startswith("heading_"):
                    venue = None
                race = re.fullmatch(r"(\d{1,2})[RＲ]\s+([^\]\r\n]+)", name)
                if race:
                    number = int(race[1])
                    key = (venue, number)
                    if not venue or not 1 <= number <= 12 or key in seen:
                        raise ValueError(f"開催情報を確認してください {day} {venue} {name}")
                    seen.add(key)
                    # Existing importer matches by number and name for non-UUID links.
                    lines.extend([f"## {venue}", f"[{number}R {race[2]}](schedule-{number}.md)"])
                elif nested and (typ in ("column_list", "column", "toggle") or name in VENUES):
                    collect(uid, venue)

        collect(page)
        if not seen:
            raise ValueError(f"{day} のレースが見つかりません")
        files[filename] = "\n\n".join(lines) + "\n"
    if not files:
        raise ValueError("日付の子ページが見つかりません")
    return files


if __name__ == "__main__":
    secret = os.getenv("NOTION_TOKEN") or getpass.getpass("Notion token: ")
    export = schedule(lambda page: children(page, secret))
    path = f"notion-schedule-{time.time_ns()}.zip"
    with zipfile.ZipFile(path, "x") as archive:
        for filename, content in export.items():
            print(content)
            archive.writestr(filename, content)
    print(path)
