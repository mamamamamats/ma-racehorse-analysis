import pathlib,json,gzip,collections,os
P=pathlib.Path(__file__).resolve().parent;load=lambda n:json.loads((P/n).read_text());summary=load('summary.json');metrics=load('metrics.json');rest=load('rest-coverage.json');provenance=load('provenance.json');models=load('rest-fitted-models.json');rows=json.loads(gzip.decompress((P/'rows-with-rest.json.gz').read_bytes()));targets=load('targets.json');held=load('held.json');leader=load('all-sample-leaderboard.json')
selected=[('saved_original','保存スコアの元◎'),('common_baseline','比較基準：レース加点のみ再構成'),('Lunknown50_Fnone_Rnone','50件未満を不明として除外'),('Lunknown100_Fnone_Rnone','100件未満を不明として除外'),('Lbaseline5_Fhistorical10_raw_Rnone','枠のみ'),('Lbaseline5_Fnone_Rall_fit_win','休養のみ・勝ち向け全件推定'),('Lbaseline5_Fnone_Rall_fit_place','休養のみ・複勝向け全件推定'),('Lunknown50_Fhistorical10_raw_Rnone','50件不明＋枠'),('Lunknown50_Fhistorical10_raw_Rall_fit_win','50件不明＋枠＋休養・勝ち向け'),('Lunknown50_Fhistorical10_raw_Rall_fit_place','50件不明＋枠＋休養・複勝向け')]
def table(period,chosen=selected):
 s='| 方式 | 対象R / 配当確認R | 単回収率 | 単勝救済/喪失 | 複回収率 | 複勝救済/喪失 | ◎変更 |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: |\n'
 for name,label in chosen:
  r=next((x for x in metrics if x['period']==period and x['name']==name),None)
  if not r:continue
  s+=f"| {label} | {r['races']} / {r['winRaces']} | {r['winROI']:.2f}% | {r['winRescued']}/{r['winLost']} | {r['placeROI']:.2f}% | {r['placeRescued']}/{r['placeLost']} | {r['changedFavorites']} |\n"
 return s
text='''# 比較N・枠・休み明け：全保存予想を使った複合探索

ユーザー指示：「これと枠、休み明けの考慮等を複合的に検証」「訓練とテストを分けず、ある予想結果全部」。**分割なしで全件を使い、比較N=5/50/100 × 枠3種類 × 休養3種類の27通りを比較した。評価は◎の救済/的中喪失、単勝・複勝の確定払戻と回収率を優先する。** 同じ全件で休養係数を当てはめた探索値であり、未使用データでの精度や将来の運用期待値とは区別する。本番式・保存予想・DBは未変更。

## 全件の範囲

- 最新mainの公開予想414文書と結果576文書を確認。旧custom-ai-v1を含め、同じ実レースの複数保存版を1件に統合して344レース。重複版70件を重ねて回収率を膨らませていない。
- 公開結果がない41R、本命取消3R、馬名と出馬表の厳密一致が取れない2Rは[保留](held.json)。残る**298R・3,637評価馬**をすべて使用。勝手に新しい予想を作って結果だけのレースへ追加していない。
- **確定単複配当が確認できるのは252R**。残る旧カスタム46Rは着順・勝ちモデルの当てはめには使うが、配当を0と捏造せず回収率の分母から除く。全組合せで同じ配当確認252Rを比較する。
- 対象日は2026/10/4〜12/27。旧custom46R・shared-six-v2の151R・現v3の101R。異なる採点版が混ざるため現方式101Rと保存レース加点の再現一致部分も別表示する。

## 全件での主な比較

'''+table('all_available')+'''
救済/喪失は元の比較基準◎が外れ→試算◎が的中／的中→外れ。確定払戻>0で判定。単勝/複勝をそれぞれ◎へ毎回100円買う仮想比較で、アプリの組合せ買い目や実運用の総回収率ではない。

全件の単複回収率が最も高かったのは**50件不明＋10年の条件別枠補正**。比較基準72.74%/71.67%から77.46%/81.67%。単勝は4件救済・2件喪失、差額+1,190円、複勝は11件救済・8件喪失、差額+2,520円。単勝も複勝も100%には届いていない。

勝ち向け休養補正を追加しても配当確認252Rの払戻は同じで、上積みなし。複勝向けの休養補正はこの組合せでは74.80%/81.15%へ下がった。休養のみは単回収率不変、複回収率がわずかに変わる程度。「全部足すほど良い」とはならなかった。

**保存元の実際の◎と比較基準の違い**：41Rでレース加点の集約値/採点走数が現資料と再現一致しなかったため、全件比較はv3のレース加点だけを各予想日より前の同一公開資料で再構成して比較した。旧方式に存在しなかったレース加点を新たに付けてはいない。保存元◎と再構成基準の選択差は1R。元スコアは別列で維持し、元◎の71.79%/73.02%からの変化を全部新ファクターの効果と称さない。

## 現方式v3だけの101R

'''+table('current_v3')+'''
現方式では50件不明＋枠で、再構成基準64.95%/80.50%→65.05%/101.09%。単勝の変化は小さく、主に複勝側の変化。休養の前走日を確認できたのは1頭だけで、その馬も基準間隔28〜89日に該当し補正0だった。**現方式101Rで休み明けを加えた上積みは実測できていない。**

## 最新12/26・27の24R（全件の内数）

'''+table('latest_weekend')+'''
この24Rは全頭の前走日が未確認なので、休養補正は全頭不明・補正なし。休養込みでも数字が同じなのは「休養が無効」という証拠ではなく、適用できていないため。良かった週末だけで全件の結論を置き換えない。

## 保存レース加点を再現できた部分

全体のうち257Rはレース加点・採点走数が保存版と一致し、配当確認は211R。

'''+table('exact_saved_level_match')+'''
ここでは50件不明＋枠の単回収率70.95%に対し、枠だけ74.83%。全件の高かった案がすべての範囲で一番良いわけではない。今回ユーザー指定どおり全件を主集計にし、この部分を独立テストとは呼ばない。

## 27通りと単一レースへの依存

[全27通り・全期間/場面別指標](metrics.json)、[単/複別の全件順位](all-sample-leaderboard.json)、[ヒートマップ](combination-roi.png)。最高値だけを残さず、全係数・全選択を保存。

50件不明＋枠の複勝増分+2,520円のうち、最大の+1,570円はグレイトフルS。これを除く他の純増は+950円。単勝増分+1,190円も、最大の増益ケースを除くと+170円。増益の集中と、拾った◎だけでなく落とした的中◎も[全入替・払戻寄与](FAVORITE-RETURNS.md)へ載せた。

## 比較N・枠の定義

- 50/100件未満の元レースは**不明として平均の分子/分母から除外**。0点評価や母数維持は今回使っていない。全走不明はレース点nullで加点項目なし。残った走の平均が上がる場合も正常。Fの能力評価除外、十分な比較件数で得た0点走の扱いは従来と同じ。
- Nは各過去走と同じ競馬場・芝ダート・距離・馬場状態の有効ラップ全体回顧数。予想日以降の全体回顧は使わない。もともとレース加点がなかった旧予想には閾値変更を適用しない。
- 枠は既取得の2016–2025年全10場の公開収録分からの凍結係数。条件は同じ競馬場・芝ダート・正確な距離・京都改修区分を維持し、件数があれば馬場・頭数帯・クラスを細分。最低200出走/20R、縮小60、係数2、上限±0.30点。別場・別距離から借りない。
- 枠3種類はなし／頭数を調整した率差／過去確定オッズで調整した率差。2026年の対象予想時オッズは使わない。[以前の枠方式](../20261227-historical-frame-on-saved/README.md)と同じ係数で、全件を見た後に幅を増やしていない。旧・不一致馬場の6Rは当時の予想対象馬場を使い、実馬場へ後から都合よく置換しない。[一致馬場だけの感度分析](metrics.json)も保存。

## 休み明けの根拠と全件当てはめ

- 実際の直前出走日を確認できたのは**933/3,637行（25.7%）**。うち932行は保存済みJRA完全履歴、追加1行はスポーツナビ保存HTMLの隣接するレース行。最後の回顧日を前走日として代用していない。
- スポーツナビは馬名タイトル・通常の馬別URL・生応答gzipのSHA256・表全体と抽出JSONの一致を検証。対象の開催日/場/芝ダート距離/本人馬番/本人着順が一意一致し、同じ表の次の実出走行まで連続して確認できた場合のみ前走として使う。取消/除外・明示的な転入転出行を実出走としない。**全期間の履歴完全性やDB紐付けを認めたものではない**。[追加根拠](sportsnavi-adjacent-gaps.json)、[保留](sportsnavi-gap-holds.json)。新規HTTP取得0。
- 間隔は28日未満241行・28〜89日514行・90〜179日141行・180日以上37行。不明2,704行。180日以上は少数である。
- 勝ち向けは298Rの全3,637行、複勝向けは配当確認252Rの全3,118行を使用。訓練/テスト分割なし。目的は勝ち／実際の複勝的中の2種類。3着内を複勝的中の代理にしていない。
- L2ロジスティックC=.1で、保存スコアのレース内標準化、頭数、採点カバー率、予想版・場・芝ダート・距離帯・クラス、前走確認可否を調整し、基準28〜89日との差を推定。区分ごと20出走・20頭・5R以上が必要。休養部分の係数だけを点数へ換算し±0.30点に制限。予想自体の6要素を再学習して置換したものではない。
- 勝ち向けでは短間隔がプラス・180日以上がマイナス、複勝向けでは基準28〜89日より他区分がマイナスとなった。これは今回の全件内の条件付き関連であり、休み明けの因果効果や一律の能力低下とは解釈しない。[係数と支持件数](rest-fitted-models.json)。
- 不明は独立した状態として保持し、新しい休養補正は0。普通の間隔だったことにも、能力0点にもしていない。全件で使うことと、確認できない特徴を捏造することを分けた。[日別カバー](rest-coverage-by-date.csv)。
- 今回は加算型の複合比較。専用の「枠×休養」などの交互作用や馬齢別効果は未検証。現方式・最新週末の休養根拠不足を解決するまでは、今回の複合値をそのまま実装しない。

## 判断と保存

この全件内では**50件不明＋小幅な条件別枠補正**が次の比較候補。休養は実データが揃った範囲で別要素として検討し、今の資料で全馬へ一律の休み明け減点を付けない。単勝/複勝で傾向が違い、最高値でも全件の回収率100%未満。購入判断時のオッズ・勝率校正がない段階で、期待値が確保できた運用モデルとは呼ばない。

当日/翌日以降に保存された予想も含む後検証。同じ結果を使って当てはめた27案の最大値は上振れを含み、将来成績の保証ではない。今回はユーザー希望に沿い全件使用し、分割検証は行っていない。

[計画](plan.json)、[データ版・入力ハッシュ](provenance.json)、[検証](validation.json)、[全馬・全組合せ試算CSV gzip](all-horse-trials.csv.gz)、[全選択JSON gzip](pick-ledger.json.gz)、[全入替JSON gzip](changed-favorites.json.gz)。全選択JSONはレースID/馬番を参照キーとし、元情報は全馬CSVへ結合できる。研究ファイルのみ保存し、アプリ・本番スコア式・公開JSON/ZIP・既存予想・承認履歴を変更しない。Firestore接続/読み書き0。

```sh
node maintenance/prediction-research/20261227-combined-all-results/build.cjs
python maintenance/prediction-research/20261227-combined-all-results/saved-prefix-gaps.py
python maintenance/prediction-research/20261227-combined-all-results/study.py
python maintenance/prediction-research/20261227-combined-all-results/write-report.py
python maintenance/prediction-research/20261227-combined-all-results/validate.py
```
'''
(P/'README.md').write_text(text)
# Show all 27 combinations, not a selected winner only.
lines=['# 全27組合せ：配当確認252Rの単複回収率','','全件当てはめ・分割なし。共通基準は72.74%/71.67%。','', '| レース点N | 枠 | 休養 | 単回収率 | 単勝救済/喪失 | 複回収率 | 複勝救済/喪失 |','| --- | --- | --- | ---: | ---: | ---: | ---: |']
for x in [x for x in metrics if x['period']=='all_available' and x['name'] not in ['common_baseline','saved_original']]:lines.append(f"| {x['level']} | {x['frame']} | {x['rest']} | {x['winROI']:.2f}% | {x['winRescued']}/{x['winLost']} | {x['placeROI']:.2f}% | {x['placeRescued']}/{x['placeLost']} |")
(P/'ALL-COMBINATIONS.md').write_text('\n'.join(lines)+'\n')
# Every favorite change for the leading no-rest combination on cash-confirmed races.
allchanges=json.loads(gzip.decompress((P/'changed-favorites.json.gz').read_bytes()));choice='Lunknown50_Fhistorical10_raw_Rnone';events=[x for x in allchanges if x['period']=='all_available' and x['model']==choice]
lines=['# 50件不明＋枠：◎入替と払戻寄与','','元＝全案共通のレース加点再構成基準。各100円の単勝・複勝を別々に集計。配当未確認は不明表示。','','| 日付・場R | レース | 元◎・着順 | 試算◎・着順 | 単払戻差 | 複払戻差 |','| --- | --- | --- | --- | ---: | ---: |']
for x in events:
 a,b=x['before'],x['after'];finish=lambda r:'中止等' if r['finish'] is None else str(int(r['finish']))+'着';pay=lambda n:'未確認' if n is None else f'{n:+.0f}円';lines.append(f"| {x['date']} {x['venue']}{x['race_number']}R | {x['race_name']} | {a['name']} {finish(a)} | {b['name']} {finish(b)} | {pay(x['winDelta'])} | {pay(x['placeDelta'])} |")
(P/'FAVORITE-RETURNS.md').write_text('\n'.join(lines)+'\n')
# A static scientific heatmap for the 27-model comparison.
try:
 os.environ.setdefault('MPLCONFIGDIR',str(P.parents[2]/'.local/matplotlib-cache'))
 import numpy as np,matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 levels=['baseline5','unknown50','unknown100'];frames=['none','historical10_raw','historical10_market'];rests=['none','all_fit_win','all_fit_place'];fig,axes=plt.subplots(2,3,figsize=(11,6.5),constrained_layout=True)
 for i,metric in enumerate(['winROI','placeROI']):
  for j,rest_name in enumerate(rests):
   ax=axes[i,j];a=np.array([[next(x for x in metrics if x['period']=='all_available' and x['level']==l and x['frame']==f and x['rest']==rest_name and x['name'] not in ['common_baseline','saved_original'])[metric] for f in frames] for l in levels]);im=ax.imshow(a,vmin=0,vmax=100,cmap='Blues')
   for r in range(3):
    for c in range(3):ax.text(c,r,f'{a[r,c]:.1f}%',ha='center',va='center',color='white' if a[r,c]>60 else 'black',fontsize=10)
   ax.set_xticks(range(3),['No frame','Raw frame','Market adj.']);ax.set_yticks(range(3),['N >= 5','N >= 50','N >= 100']);ax.set_title(('Win' if i==0 else 'Place')+' / rest: '+['none','win fit','place fit'][j]);ax.set_xlabel('Historical frame variant')
 fig.colorbar(im,ax=axes,label='Return / stake (%)',shrink=.8);fig.suptitle('All-sample exploration: 27 combinations; confirmed payouts in 252 races\nSame observations used for rest fitting and evaluation',fontsize=12);fig.savefig(P/'combination-roi.png',dpi=180);plt.close(fig)
except ImportError:pass
print('Report, all-combination table and favorite-return list written.')
