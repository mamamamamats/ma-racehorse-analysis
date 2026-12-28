from pathlib import Path
import json,hashlib
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parent;rows=json.loads((P/'bands.json').read_text());summary=json.loads((P/'summary.json').read_text());d=pd.read_csv(P/'horse-ledger.csv.gz');s=d[d.engine_version=='shared-six-race-level-v3']
def select(scope,view):return [x for x in rows if x['scope']==scope and x['view']==view]
def table(view,key,order,scope='current_v3'):
 a=select(scope,view);a.sort(key=lambda r:order.index(r[key]) if r[key] in order else 99)
 text=['|条件|対象頭数（レース数）|勝利数|勝率|3着内数|3着内率|単勝回収率|複勝回収率|','|---|---:|---:|---:|---:|---:|---:|---:|']
 for r in a:
  fmt=lambda k:'未確認' if r.get(k) is None else f'{r[k]:.1f}%'
  text.append(f'|{r[key]}|{r["horses"]}（{r["races"]}）|{r["wins"]}|{fmt("win_pct")}|{r["top3"]}|{fmt("top3_pct")}|{fmt("win_roi_pct")}|{fmt("place_roi_pct")}|')
 return '\n'.join(text)
scoreorder=['<2','2–<3','3–<4','4–<5','5–<6','6–<7','7–<8','8–<9','9+'];gaporder=['同点首位','0–<0.25','0.25–<0.5','0.5–<1','1–<1.5','1.5–<2','2–<3','3+']
text='''# 保存スコアと点差から見た勝率・3着内率

採点ロジックを変えず、スコア計算後の馬券判断のための実測集計。◎○▲の印に限定しない。休み明け・枠・回顧の再計算や新しい加点は一切行わない。

## 対象・定義

2026/10/4〜12/27の保存予想298レース・3,637頭走を重複排除済みの研究データから使用。現在方式shared-six-race-level-v3の**101レース・1,288頭走を主集計**、旧v2の151R・旧v1の46Rは別表に分離。採点方式を混ぜた絶対点数を本番へ持ち込まない。各馬の保存scoreをそのまま使用し、変更後の仮スコアは使わない。

好走＝3着以内。出走中止5頭は非勝利・3着外として含む。結果未確認を負けとして追加しない。0点も保存値として保持するが、低能力と履歴不足を区別できないため、0点だけの集計も別途出す。現在方式の0点は36頭・1勝・3着内5頭。評価不能を0%にするものではない。

首位との差＝そのレースの最高保存スコア−当該馬の保存スコア。首位の次点差＝最高点−2番目の点。同点首位は全頭を残すため、現在方式の首位は110頭/101R。馬番で恣意的に1頭だけ選ばない。同点の順位は共有順位（例1位・1位・3位）。表の範囲は下限を含み上限を含まない。「同点首位」は首位からの差0（浮動小数の1e-9未満も同点扱い）。

当該馬が保存予想にいない場合の推定はできない。現在方式の採点頭数割合は平均88.5%、最小60%。勝ち馬4頭は対象スコアに含まれず、101R全勝馬ではなく97勝馬を含む部分集合。レース全頭の確率合計をこの表だけで1に正規化しない。

過去の全結果を使用し訓練/テスト分割なし。発走前の保存時刻を確認済みの実時間予想とは呼ばない。数値は保存スコアの事後集計で、将来の利益保証ではない。Firestore接続・読み書き0、本番変更0。

## 現在方式：全馬のスコア別

'''+table('score_all','score_band',scoreorder)+'''

高スコアほど3着内率が高くなる傾向は6〜7点まで見えるが、勝率は単調増加ではない。7点以上は合計37頭しかなく、8〜9点は5頭。高得点の細かい境界をそのまま買いルールにしない。例えば全馬6〜7点の勝率15.4%と、スコア首位6〜7点の勝率17.2%は別の母集団。

## 現在方式：スコア首位と次点の差

'''+table('leader_gap_coarse','leader_gap_coarse',['0–<0.5','0.5–<1','1–<2','2+'])+'''

1〜2点差は6勝/23頭、3着内14/23頭で好走率60.9%。2点以上では6/13頭＝46.2%に下がり、点差が大きいほど必ず良いとは確認できない。1〜2点差の勝率26.1%のレース単位再抽出95%範囲は約8.7〜43.5%と広い。現時点で「1点以上なら単勝」を確定しない。

## 現在方式：首位からどの程度離れた馬か（全順位）

'''+table('behind_all','behind_band',gaporder)+'''

首位に近いほど常に高勝率という単純な関係でもない。相対差だけでなく、その馬の絶対スコアと合わせる必要がある。首位差1〜1.5点の複勝回収率128.3%などを、多数の表から後付けで選んだ最適ルールとして扱わない。

## 同じ点数でも、首位の場合

'''+table('leader_score','score_band',scoreorder)+'''

## スコア順位別（印とは独立）

'''+table('rank_all','rank_band',['1','2','3','4–5','6+'])+'''

2位の勝率14.4%、3着内率39.2%。対抗単勝・複勝を検討から除外する理由はないが、必要なオッズと推定精度を別途確認する。

## 実際の採用に向けた形

1. **まず採用できるものは実測の表示**：「この採点方式のスコア帯で勝率○%、3着内率○%、○頭/○レース」を印と関係なく各馬に対応付ける。率だけの表示は避ける。
2. **購入条件は絶対スコア＋首位差で評価**。2次元表はbands.jsonのscore_x_behind、首位はleader_score_x_gap。細分化で件数が足りなければ率を0にせず「推定不足」とし、より広い1次元集計を参考表示する。ここでの少数表示基準は50頭未満または30レース未満で、成績最大化で選んだ最適閾値ではない。
3. **連続確率への学習はこの実測と照合してから**。スコア・首位差など計算後の情報だけを入力するモデルを使い、予測確率と実際の各帯の勝率が合うかを確認する。複勝の的中条件は出走頭数により2着以内となる場合があるため、3着内率を無条件に複勝確率と同一視しない。
4. **必要オッズは研究上の参考値**。逆勝率は集計帯の損益分岐の単純計算で、特定オッズが付いた馬の条件付き勝率ではない。現状はリアルタイム価格がなく、推奨購入への自動採用はまだ行わない。ワイド・馬連は各馬の率の掛け算ではなく組合せの同時的中を別に集計する。

この方式は◎以外の単勝・複勝にも使える。スコア算出と馬券判断を分け、既存の保存予想や採点式を変更せず後段で参照する。

## 不確実性・回収率の読み方

bands.json/csvに勝数・3着内数・Wilson95%範囲・レースを単位とした500回再抽出の95%範囲・精算可能頭数を保存。同一レース内の全馬をまとめて再抽出する。繰り返し出走する同じ馬の依存や、多数の条件探索までは補正していない。単勝/複勝回収率は確定配当のあるレースに各該当馬100円ずつ賭けた過去実測、払戻0と配当欠損を区別。3着内率とは精算母集団が異なる場合があるため精算件数を機械データに残す。旧v1は配当未確認でROIなし。確定配当は発走前オッズではない。

[全帯・全クロス集計](bands.csv)／[機械用集計](bands.json)／[全馬台帳](horse-ledger.csv.gz)／[集計コード](analyze.py)／[データ版・出典](summary.json)／[図](score-outcomes.png)。0.5点刻み・旧方式別も全ファイルに含む。次回は保存予想/結果の新しいmanifestを確認し、元データの重複排除とscore不変を検証して本スクリプトを再実行する。過去298Rだけを「最新全件」と繰り返し称さない。
'''
(P/'README.md').write_text(text)
a=select('current_v3','score_all');a.sort(key=lambda r:scoreorder.index(r['score_band']));fig,axes=plt.subplots(1,2,figsize=(12,4.6))
for ax,col,ci,title in [(axes[0],'win_pct','win_race_bootstrap95','Win rate'),(axes[1],'top3_pct','top3_race_bootstrap95','Top-3 rate')]:
 vals=[r[col] for r in a];low=[v-100*r[ci][0] for r,v in zip(a,vals)];high=[100*r[ci][1]-v for r,v in zip(a,vals)]
 ax.errorbar(range(len(a)),vals,yerr=[low,high],fmt='o-',capsize=3);ax.set_xticks(range(len(a)),[r['score_band']+'\nn='+str(r['horses']) for r in a],rotation=20);ax.set_title(title);ax.set_ylabel('%');ax.set_xlabel('Saved score band');ax.grid(alpha=.2)
fig.suptitle('Current scoring engine: 101 races / 1,288 scored starts\nEmpirical rates; race-bootstrap 95% intervals; no holdout');fig.tight_layout();fig.savefig(P/'score-outcomes.png',dpi=170);plt.close(fig)
policy={'schemaVersion':1,'engineVersion':'shared-six-race-level-v3','mode':'empirical-reference-only','horseScoreField':'score','sourceSha256':summary['sourceSha256'],'rows':select('current_v3','score_all')+select('current_v3','behind_all')+select('current_v3','score_x_behind'),'missingCell':'insufficient-estimation-never-zero','scoreCalculationChanges':False,'automaticPurchaseRecommendations':False,'minimumReferenceStarts':50,'minimumReferenceRaces':30,'minimumsOptimizedForROI':False}
(P/'calibration-reference.json').write_text(json.dumps(policy,ensure_ascii=False,indent=2)+'\n')
(P/'artifact-hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(P.iterdir()) if p.is_file() and p.name!='artifact-hashes.json'},indent=2)+'\n')
print('report, chart and reusable reference saved')
