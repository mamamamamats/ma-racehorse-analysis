import pathlib,json
P=pathlib.Path(__file__).resolve().parent;load=lambda n:json.loads((P/n).read_text());metrics=load('metrics.json');sub=load('stratified-metrics.json');run=load('run-summary.json');prov=load('input-provenance.json');coverage=load('weight-coverage.json');changes=load('changed-favorites-with-margins.json');labels={'baseline':'現行保存予想','10y_raw_weak':'10年・弱め（0.5倍）','10y_raw_standard':'10年・標準（主案）','10y_raw_strong':'10年・強め（2倍）','5y_raw_standard':'5年・標準','10y_market_standard':'10年・過去オッズ調整'}
def table(rows):
 text='| 方式 | R | 1着 | 3着以内 | 3着内率 | 単回収率 | 複回収率 | 本命変更 |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n'
 for x in rows:text+=f"| {labels[x['method']]} | {x['races']} | {x['wins']} | {x['top3']} | {x.get('top3Pct',x['top3']/x['races']*100):.1f}% | {x['winROI']:.1f}% | {x['placeROI']:.1f}% | {x['changedFavorites']} |\n"
 return text
current=[x for x in sub if x['period']=='current_engine_v3'];allrows=[x for x in metrics if x['period']=='all_saved'];latest=[x for x in metrics if x['period']=='latest_weekend'];prior=[x for x in metrics if x['period']=='prior_day_saved']
text='''# 過去5〜10年の枠成績を既存の保存予想に加えた検証

ユーザー依頼：「このレースの集計で枠順の重みつけるとしたら？ 現状存在する予想に対して検証」。**本番への適用は依頼されていないため、保存予想の元スコアへ研究上の枠点を足し、本命だけを再比較した。6因子・適性点・レースレベル加点を再計算せず、元の評価やスコアも変更していない。**

**現在方式77Rでは、枠の単純な条件補正は16勝/38好走のまま。強めると37好走へ低下。過去オッズで実力差を調整した案だけ39好走だが、増分は同点だった寒椿賞1件に限られる。大きな枠加点を採用する根拠は確認できない。**

## 現在方式での結果（12/12・13・19・20）

保存版 `shared-six-race-level-v3` の77R。同じ77R・同じ元スコアと払戻で比較。3着内は確定3位以内。単・複回収率は各本命へ100円ずつ買った場合の確定払戻÷投資で、アプリの既存買い目全体の回収率とは異なる。

'''+table(current)+'''
弱め/標準は寒椿賞の本命が1件変わったが、4着→6着で的中・払戻は不変。強めはさらに12/12中京のクラテロス2着→ガーネットテソーロ10着に変わり、好走を1頭落とした。5年案では12/19阪神でココロヅヨサ1着→アメリカンバー3着となり、勝数が減った。

過去オッズ調整案は寒椿賞のマルモリマイベスト4着→イチネンハナグミ3着。両馬の元スコアは完全同点の4.35。枠補正はそれぞれ−0.00663点、+0.00642点であり、大きな点差を逆転したわけではない。前に調べた不足因子補正が同レースで選んだ馬とも異なる。増えた1件だけで方式を選ばない。

## 旧方式も含めた保存予想228R（11/14〜12/20）

'''+table(allrows)+'''
主案は13Rの本命が変わり、好走を4頭拾って3頭落とす差引+1頭（+0.44pt）。開催日単位の対応ありブートストラップ95%参考区間は−1.93〜+2.52ptで、改善が確実とはいえない。13件中7件は元スコア完全同点、その他も本命との点差0.05点未満。古い採点版の比較を現在方式の改善と混同しない。

## 直近の公開結果がある週末（12/19・20、37R）

'''+table(latest)+'''
12/26・27は出馬表があっても公開の予想・結果が未追加なので、成績比較には使っていない。[公開manifestの実取得](freshness.json)はローカルとSHA256一致、書出し時刻2026/12/26 UTC。データ不足を最新週末の成績で補ったことにはしていない。

## 枠の点数の作り方

学習には前の[全10場・過去10年の公開収録分](../20261227-jra-history-source/README.md)32,788R・延べ457,904出走を使う。10年は2016–2025、5年は2021–2025。最も新しい学習結果日は2025/12/28、比較した保存予想の最初は2026/11/14。**2026年の着順・オッズ・回顧評価を枠点の算出へ戻していない。** ただし公開データの取得・本研究の実施自体は2026年末なので、当時そのまま運用できたことを実証する検証ではない。

1. 同じ競馬場・芝ダート・正確な距離・改修区分で集計し、十分な場合はクラス・馬場・実出走頭数帯も揃える。京都は2023/4/22の再開前後を分離。札幌に東京の枠成績を借りるような参照はしない。
2. 基本案の期待3着内数は、各出走馬へ `min(3,実出走頭数)/実出走頭数` を配分する。頭数差による3着内率の違いを調整するが、能力・人気の偏りを除いた因果効果ではない。
3. 各条件・枠の「実際の3着内数−期待数」を分母に60頭を足して縮小し、同条件全体のずれも引く。
4. `枠点 = clip(強度 × 2 × {(枠実績−枠期待)/(枠頭数+60) − (条件実績−条件期待)/(条件頭数+60)}, −0.30, +0.30)`。この点を**保存総合スコアへ加算**する。完全同点時は元の保存順位→馬番の順。最初に0点で元の本命を全件再現した。
5. 枠ごと200出走以上・20R以上が必要。細かい条件から同競馬場・正確な距離の範囲で参照し、足りなければ0点にする。[固定した定義・階層](plan.json)。定義・係数・閾値は結果を見て最適化していない。複数案の比較そのものは探索である。

通常強度では実際の加減点の絶対値平均約0.030点、最大約0.162点。2,810評価馬のうち2,540頭は参照条件が足り、270頭は0点扱い。5年案は423頭が0点。[適用範囲](weight-coverage.json)。過去成績の率をそのまま数点の加点や総合スコアの倍率に変換したわけではない。

過去オッズ調整案だけは、歴史上の確定単勝オッズの逆数をレース内で正規化し、Plackett–Luce順位モデルの厳密な上位3位包含確率を期待値に使う。1頭目・2頭目・3頭目の順序を足し上げ、各レースの期待頭数が3（3頭以下は実頭数）になることを検証した。**対象の2026年予想時のオッズは不要で、取得も使用もしていない。** この期待値モデル自体が能力の完全な調整ではなく、人気に織り込まれた枠効果も差し引く可能性がある。単純案との比較は感度分析に留める。

## 対象・保存時点の注意

- 390予想文書のうち、標準6因子重み・対象馬場が一致する版を1R1件にした既存固定一覧231Rを使用。同レースの重複版・カスタム重みは足し合わせない。元の本命が取消の3Rは全方式から除外し、228R・採点可能2,810頭。
- 出馬表の全馬番、結果の全行、保存馬名・馬番、日付・競馬場・芝ダート・距離、保存枠/出馬表枠と1〜18頭の正規配置を照合。枠不一致0。取消後の頭数で枠を振り直さない。未知/採点なしの馬へ点数を作っていない。
- 歴史上の学習資料は全10場を含む。一方、この保存予想の検証範囲は京都38・東京42・福島30・中京51・中山32・阪神35R。新潟・小倉・札幌・函館の保存予想は今回の比較対象にないため、その4場のアプリ予想改善は未検証。新潟直線1000mの外枠傾向が強くても、今回のテスト成績がそれを検証したことにはならない。
- 全228Rの保存時点は前日14R・同日で発走前未確認188R・翌日以降26R。現在方式77Rも同日68R/翌日以降9R。**保存予想を利用した後検証であり、実際の発走前予想としての精度ではない。** 過去の研究で結果を見た期間の再利用でもあり、未使用ホールドアウトとは称さない。
- [以前保存した公式履歴による日付照合の件数](saved-races.json)も付けたが、すべての保存予想を独立した公式資料で全件検証したという意味ではない。公開データ同士の整合性確認を行った。
- 学習元はNetkeiba由来と提供者が記すCC BY 4.0のKaggle公開資料。全JRAの網羅性は未確定、内外回り・仮柵位置などの欠測も残る。[元資料・帰属](../20261227-jra-history-source/sources.json)。これらを未確認のまま補正を本番採用しない。

### 前日に保存されていた分だけの参考比較

'''+table(prior)+'''
この14Rも小標本であり、方式選択の根拠にはしない。同日保存を一律発走前として扱わないため分離している。

## 変更馬の全一覧・再現資料

- [本命が変わった全ケース、元点差付き](changed-favorites-with-margins.json)。本命変更ゼロを含む全選択は[pick-ledger.json](pick-ledger.json)。
- [全馬の元スコアと各試算 CSV gzip](all-scored-trials.csv.gz)。元のスコア列は上書きしていない。
- [馬ごとの補正根拠 JSON gzip](bonus-provenance.json.gz)：条件階層・学習年・枠頭数・期待数・補正点を保存。
- [全10場の学習済み条件別残差 CSV gzip](historical-frame-weights.csv.gz)、[歴史上の期待数 CSV gzip](historical-expectations.csv.gz)。
- [指標](metrics.json)、[現行/旧版/場別指標](stratified-metrics.json)、[出典ハッシュ](input-provenance.json)、[検証結果](validation.json)。

本番採用は保留。次に試すなら、今回の固定案を未使用の結果へ適用し、同点補助としての効果と広い点差の逆転を分けて確認する。同点案だけを後から選ぶ場合も新しい仮説として扱う。今のデータで係数を増やし続けて最良の数字を探さない。

```sh
python maintenance/prediction-research/20261227-historical-frame-on-saved/build-saved.py
python maintenance/prediction-research/20261227-historical-frame-on-saved/study.py
python maintenance/prediction-research/20261227-historical-frame-on-saved/summarize.py
python maintenance/prediction-research/20261227-historical-frame-on-saved/write-report.py
python maintenance/prediction-research/20261227-historical-frame-on-saved/validate.py
```

すべて保存済み公開データからオフライン再現できる。Firestore接続・読み書き0。アプリ、既存採点式、予想スナップショット、公開JSON/ZIPの変更0。
'''
(P/'README.md').write_text(text)
# A human-readable list is easier to review than JSON, with every changed favorite retained.
lines=['# 本命が変わった試算（全方式）','','元スコア・馬番・枠は保存版。結果は後検証。全方式で元の本命と同一の母集団を使用。','', '| 方式 | 日付・場・R | レース | 元の本命（枠・元点・着順） | 試算本命（枠・元点・着順） | 元→試算の補正点 |','| --- | --- | --- | --- | --- | --- |']
for x in changes:
 a=x['before'];b=x['after'];fmt=lambda q:f"{q['name']}（{q['bracket']}枠・{q['score']:.4f}・{int(q['finish']) if q['finish'] is not None else '中止等'}着）"
 lines.append(f"| {labels[x['method']]} | {x['date']} {x['venue']}{x['raceNumber']}R | {x['raceName']} | {fmt(a)} | {fmt(b)} | {x['bonusBefore']:+.4f}→{x['bonusAfter']:+.4f} |")
(P/'CHANGES.md').write_text('\n'.join(lines)+'\n')
