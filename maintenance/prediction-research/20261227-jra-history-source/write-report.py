import json,pathlib,pandas as pd
P=pathlib.Path(__file__).resolve().parent;s=json.loads((P/'summary.json').read_text());tests=json.loads((P/'weight-test-summary.json').read_text())['tests']
rows=[]
for v in ['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉']:
 r=next(x for x in s['venues'] if x['venue']==v);rows.append(f"| {v} | {r['races']:,} | {r['starts']:,} |")
f=pd.read_csv(P/'10y-frame-stats.csv');examples=[]
for v,surf,dist in [('新潟','芝',1000),('東京','芝',1600),('札幌','ダート',1700),('函館','芝',1200),('小倉','芝',1200)]:
 t=f[(f.level=='course_distance')&(f.venue==v)&(f.surface==surf)&(f.distance==dist)].set_index('bracket')
 a,b=t.loc[1],t.loc[8];examples.append(f"| {v} {surf}{dist}m | {int(a.starts):,}頭 / {a.top3_pct:.1f}% | {int(b.starts):,}頭 / {b.top3_pct:.1f}% |")
text=f'''# JRA過去5年・10年：全10場の枠別成績（公開収録分）

ユーザーの訂正を受け、アプリ登録492Rから離れ、外部公開データを取得して再集計した。**2026年は途中年として含めず、10年=2016–2025年、5年=2021–2025年。平地のみ。JRA全件集計の完了とは扱わない。**

10年間：**{s['finalRaces']:,}R・延べ{s['starts']:,}出走**。5年間：**{s['fiveYearRaces']:,}R・延べ{s['fiveYearStarts']:,}出走**。取消・除外{s['nonstarters']:,}行は出走分母から除外。競走中止・失格は出走として含める。

## 取得元・完全性

- [takamotoki / JRA Horse Racing Dataset](https://www.kaggle.com/datasets/takamotoki/jra-horse-racing-dataset) v1。1986/1/5–2021/7/31との提供者記載。2016年以降の該当分のみ使用。
- [charischerw / JRA Pedigree Graph Research Data 2010–2025](https://www.kaggle.com/datasets/charischerw/jra-pedigree-graph-study-2010-2025) v1。研究「Evaluating Pedigree Graph Features Beyond Recent Form and Market Information in Horse Racing」の修復済み元レース表・出走馬表を使用。**提供者自身が全JRAの網羅データではないと明記**。その研究の学習済み予想・血統特徴量・モデルは流用していない。
- いずれもNetkeiba由来という提供者記載。JRA公式から直接取得したデータではない。ライセンスは提供者表示のCC BY 4.0。takamotoki、charischerw/上記研究、および原資料Netkeibaに帰属。加工は対象年・平地の抽出、表記正規化、検証、集計。
- 元ZIP SHA256 `{s['inputHashes']['oldZip']}`。修復済SQLite SHA256 `{s['inputHashes']['recentSqlite']}` は提供者DATA_INVENTORYの値と一致。[出典・ハッシュ](sources.json)、[提供者README](source-README.md)、[ライセンス](source-LICENSE.txt)、[仕様](DATA_DICTIONARY.md)を保存。
- JRA公式report本文GETは403。再試行や別経路による制限回避はせず終了。[HTTP記録](http-probes.json)。Kaggleの公開ダウンロードを通常HTTPで利用。ログイン・有料API・課金は利用していない。
- 新データ{s['recentInputRaces']:,}R、旧データ{s['oldInputRaces']:,}R。重複{s['sharedRunnerComparisons']:,}頭の開催日・競馬場・芝ダート・距離・馬場・枠番・着順・出走状態に不一致0。馬場の「稍→稍重」「不→不良」を同義正規化し、旧500万/1000万/1600万条件を1勝/2勝/3勝に揃えた。原本は変更していない。
- 新データにない旧データ{s['oldOnlyAddedRaces']:,}Rを補完。raceId+馬番で重複排除。枠はデータに記録された枠番を使用し、1〜18頭の正規枠配置と照合。取消後の頭数で枠を再割当しない。本文や馬名の部分一致は利用していない。
- [年別×競馬場別の収録件数](year-venue-coverage.csv)は実測値。公式年間全レース一覧との突合・未収録raceId一覧の確定は未完了。既知の開催回内で日次番号が抜ける疑い35件は[suspected-meeting-day-gaps.json](suspected-meeting-day-gaps.json)へ保存したが、開催順変更などの確認前なので確定欠損とは数えない。特に2021年後半〜2025年は旧データの補完範囲外。母集団の網羅率や欠損の無作為性は保証できない。

## 全10場の収録範囲（10年間）

| 競馬場 | レース数 | 出走数 |
| --- | ---: | ---: |
'''+ '\n'.join(rows)+'''

## 成績ファイル

- [過去10年の全条件・枠別CSV](10y-frame-stats.csv)
- [過去5年の全条件・枠別CSV](5y-frame-stats.csv)
- [正規化した出走行 gzip](normalized-runners.csv.gz)
- [集計サマリー](summary.json)

CSVの`course_distance`は競馬場×芝ダート×正確な距離×改修区分×枠、`going_field`はさらに馬場状態×頭数帯、`class`はクラス別。勝率・連対率・3着内率を別々に示す。3着内率は常に着順3位以内であり、7頭以下の複勝払戻対象2位以内とは異なる。頭数帯は実出走頭数2–7/8–11/12–15/16–18。枠は取消前の元配置。中止・失格は好走に数えず、同着は確定着順で数える。

京都は2023/4/22の改修再開前後を分離。内回り/外回り・A/B/Cコース・仮柵位置・開催何日目は新旧両方で信頼して揃う項目がないため未分離。京都以外を「対象期間内」と表すのは改修が皆無という意味ではない。新潟芝1000は距離・競馬場で独立し、他場から枠補正を借りない。

### 例：1枠と8枠の3着内率（10年間の収録分）

| 条件 | 1枠 出走数 / 3着内率 | 8枠 出走数 / 3着内率 |
| --- | ---: | ---: |
'''+ '\n'.join(examples)+'''

枠別の出走数は異なるため、勝利数の比較ではなく出走数を分母にした率を使う。上表は人気・実力・頭数構成を揃えていない記述集計であり、そのままアプリの加点に変換しない。CSVのWilson95%区間は単純な出走行単位の参考区間で、同レース・同一馬の相関や多重比較を補正していない。

## 仮重みの探索：本番反映なし

全条件の枠率だけで本番スコアを変えるのを避け、確定単勝オッズの逆数を同レース内で正規化した基準予測との残差を計算した。競馬場×芝ダート×正確な距離×改修区分ごとに枠別残差を60頭相当で縮小、200出走/20R未満は0。枠別残差から条件平均を差し引き、対数倍率±0.10に制限。これは**アプリのスコア点ではなく研究用確率倍率**。確定オッズを使うため実時間の予想検証でもない。収録欠損・コース情報不足は残る。

| 学習→検証 | 検証R | 基準→補正の勝数 | 基準→補正の3着内数 | 勝者対数損失 基準→補正（小さいほどよい） |
| --- | ---: | ---: | ---: | ---: |
'''
for t in tests:
 text+=f"| {t['split']} | {t['testRaces']:,} | {t['baselineWins']:,}→{t['adjustedWins']:,} | {t['baselineTop3']:,}→{t['adjustedTop3']:,} | {t['baselineWinnerLogLoss']:.6f}→{t['adjustedWinnerLogLoss']:.6f} |\n"
text+='''
補正による改善は確認できない。アプリ採用・本番スコア変更は0。全期間で再集計した探索係数は[exploratory-full-period-weights.csv](exploratory-full-period-weights.csv)、固定した各学習期間の係数・レース別比較・[検証指標](weight-test-summary.json)も保持。検証期間を再利用するため、今後このデータで方式を選ぶ場合も探索扱いとする。研究の既存6要素や重みは変更しない。

## 再実行・残作業

```sh
python maintenance/prediction-research/20261227-jra-history-source/fetch-inputs.py --output-dir /tmp/jra-public-inputs
python maintenance/prediction-research/20261227-jra-history-source/study.py --sqlite /tmp/jra-public-inputs/recent.sqlite --old-zip /tmp/jra-public-inputs/old.zip
python maintenance/prediction-research/20261227-jra-history-source/weight-study.py
python maintenance/prediction-research/20261227-jra-history-source/coverage-audit.py
python maintenance/prediction-research/20261227-jra-history-source/write-report.py
python maintenance/prediction-research/20261227-jra-history-source/validate.py
```

取得スクリプトは公開Kaggle v1に限定しHTTPエラーで停止。原本約100MB ZIP/175MB SQLiteはGitに入れず、入力URL/ハッシュ・公開ライセンス・最小限の正規化出走行と集計を保持する。取得版が変わった場合は既存版と混ぜず別runにする。

次は公式年間開催一覧などの独立した資料で、2016–2025年の全raceIdと平地/障害区分を確定し、収録raceIdとの差集合を作る。未収録レースを通常公開資料から少量ずつ補完し、全件に近づける。JRA-VAN等の正規エクスポートを利用する場合も有料契約は別途ユーザー指示が必要で、今回は行っていない。その後、内外回り・仮柵・人気・頭数・クラス・開催時期を揃えて補正を再検証する。

Firestore接続・読み取り・書き込み0。アプリ・公開索引・公開馬マスター・採点式・保存予想の変更0。
'''
(P/'README.md').write_text(text)
