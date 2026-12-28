from pathlib import Path
import json,gzip,collections,datetime,hashlib
P=Path(__file__).parent;read=lambda n:json.loads((P/n).read_text());r=read('results.json');p=read('source-provenance.json');c=read('comparison.json');d=json.loads(gzip.decompress((P/'dataset.json.gz').read_bytes()));f=read('previous-frozen-weekend.json');old=json.loads((P.parent/'20261221/results.json').read_text());week=r['metrics']['weekend'];cum=r['metrics']['outOfTimeCumulative'];pc=c['population'];fmt=lambda x:f'{x:.1f}';pct=lambda x:f'{x*100:.1f}%';names={'score':'固定標準：重み全3','previous_spec_lr':'6要素モデル','full_counts_lr':'件数条件付きモデル','extended_lr':'休養・脚質等の追加モデル'}
def metricrow(name,m):return f"|{name}|{m['wins']}/{m['races']}（{pct(m['winRate'])}）|{m['places']}/{m['races']}（{pct(m['placeRate'])}）|{fmt(m['winROI']['percent'])}%|{fmt(m['placeROI']['percent'])}%|\n"
header='|方式|1着|3着以内|単勝回収率|複勝回収率|\n|---|---:|---:|---:|---:|\n';frozen=header+metricrow(names['score'],week['score'])+metricrow('前週候補：適性加点半分',week['weight_bonus_half'])+''.join(metricrow('12/21凍結・'+names[k],f['models'][k]) for k in ['previous_spec_lr','full_counts_lr','extended_lr']);cumulative=header+''.join(metricrow(names[k],cum[k]) for k in names)+metricrow('適性加点半分',cum['weight_bonus_half'])
contrib='|要素|前週の直近係数|今回の直近係数|係数差|同154Rで除外した場合の好走率低下|\n|---|---:|---:|---:|---:|\n';labels={'overall':'総合評価','venue_factor':'競馬場適性','distance_factor':'距離適性','going_factor':'馬場適性','form':'調子指数','lap':'ラップ適性'}
for k,x in c['factorCoefficientChanges'].items():contrib+=f"|{labels[k]}|{x['previousLatest']:.3f}|{x['currentLatest']:.3f}|{x['change']:+.3f}|{x['currentRemovedLossPP']:+.2f}pt|\n"
weights='|案：総合/場/距離/馬場/調子/ラップ|適性加点倍率|今週の3着内|今週 単/複回収率|累積の3着内|\n|---|---:|---:|---:|---:|\n'
plan=read('plan.json')
for t in plan['weightTrials']:
 k='weight_'+t['id'];a,b=week[k],cum[k];w=t['weights'];weights+='|'+ '/'.join(str(w[x]) for x in ['overall','venue','distance','condition','form','lap'])+f"（{t['id']}）|{t['bonusScale']}|{a['places']}/{a['races']}|{a['winROI']['percent']:.1f}% / {a['placeROI']['percent']:.1f}%|{b['places']}/{b['races']}|\n"
newtable='|追加要素|累積154R：救済/喪失・好走率差|直近19R：救済/喪失・差|\n|---|---|---|\n'
for k,label in [('layoff','実際の前走からの休養'),('style_pace','脚質×事前の展開仮説'),('course_change','前走からの条件替わり')]:
 a=r['newFactorLeaveGroupOut'][k];b=r['weekendNewFactorLeaveGroupOut'][k];newtable+=f"|{label}|{a['gain']}/{a['loss']}・{a['placeRateDifferencePP']:+.2f}pt|{b['gain']}/{b['loss']}・{b['placeRateDifferencePP']:+.2f}pt|\n"
sampletable='|非F回顧数（標準で選ばれた馬）|R|1着|3着以内|3着内率|\n|---|---:|---:|---:|---:|\n'
for x in r['sampleCountAssociation']:
 if x['factor']=='overall_count':sampletable+=f"|{x['countBin']}|{x['races']}|{x['wins']}|{x['places']}|{pct(x['placeRate'])}|\n"
text=f'''# 2026/12/28 週次継続研究：12/26–27の追評価

**週次台帳へ19Rを追加し累積193R・2,500頭、日付順の時系列評価154Rへ更新した。全件探索では既に使った週末なので、まっさらな未使用データの追加は0件。** 前週12/21に凍結した推定器はこの週末のラベルを未学習のため再学習せず追評価したが、後日の全件探索モデルに対する新規テストとは呼ばない。アプリ・DB・本番の重みは変更しない。

## 追加対象と鮮度・不足

12/26の8R＋12/27の11R＝新週末19R。前週174Rを全保持し、削除0件・重複0件・過去補完0件で193Rになった。期間2026/10/4〜12/27。学習専用39R、時系列評価154R（前週135R）。旧157R/121Rは歴史的参考値としてのみ残し、最新件数に流用しない。

公開ZIPは{p['zipExportedAt']}、prediction-dataは{p['archiveExportedAt']}。同じdayIdでは新しいprediction-dataを優先し、片方だけのIDは統合する。venues全体のJSON差は{len(p['daySourcesDisagree'])}日だが、メタデータ差を含むため全て内容矛盾とは扱わない。重複raceIdの実内容矛盾1件は除外。[データ版・SHA256・矛盾ID](source-provenance.json)。現在公開の回顧修正は既承認の保存値のみ使い、承認待ち15件や未適用の紐付け候補は特徴量に上書きしない。

|日付|出馬表|保存予想文書|結果|全体回顧|遡及対象|
|---|---:|---:|---:|---:|---:|
|12/19|35|18|35|35|13|
|12/20|35|20|35|35|11|
|12/26|23|11|23|23|8|
|12/27|23|13|23|23|11|

新週末の公開46Rから、新馬/未勝利等の対象クラス外22R、採点可能馬80%未満5Rを除いた19R。12/26中山10R・12/27阪神5Rの位置はZIP/公開JSONに出馬表・結果がなく、意図的な対象外か未反映かはこの公開資料だけで断定しない。両日自体のデータは存在するため、欠測日として丸ごと扱わない。[対象raceId・除外・根拠](dataset.json.gz)。

直近週末の公式履歴による独立な日付/コース/本人着順支持は0R。保存済み公式履歴の取得時点が古く、公開出馬表と結果の同日raceIdの整合で暫定集計している。公式確認済みの全件とは称さない。対象日以降に走ったレースの回顧・不明日付{p['reviewDateAudit']['undated']:,}件・矛盾{p['reviewDateAudit']['conflict']}件は予測用の履歴から除外。過去レースへの後日評価修正は遡及版だけに使うため、当時入手できた情報だけの実時間再現ではない。Fは能力採点対象から除外し、不明と低評価を混同しない。

## 前週に凍結したモデル：19Rを再学習せず追評価

凍結ファイルは[12/21のモデル](../20261221/fitted-models-for-next-week.json)。Git保存日時12/21、学習終端12/20、直近週末のraceIdを学習対象に含めないことを確認。特徴量は現在の修正済み回顧から対象日より前だけを再構成しているため、当時の入力の完全再現ではない。固定標準は6重み全3、既定の適性/レース加点を維持。各方式の上位1頭に単複各100円、全19Rの確定払戻で比較。

{frozen}

件数条件付き・拡張モデルは標準より3着内2件多いが、前者の複勝70.5%、後者61.1%で標準126.8%を下回る。回収率と3着内率を混同しない。標準の複勝払戻2,410円のうち、12/26中山12Rビーオンザカバーの1,570円が65.1%。その1Rを除くと18R・46.7%。標準の126.8%も安定した利益や期待値を意味しない。

標準5/19の3着内率95% Wilson区間は11.8〜48.8%、件数条件7/19は19.1〜58.9%。2開催日だけなので日単位bootstrapの精密な差の区間は出さない。同じ週末を26→27の日付順に追加学習する別評価では、6要素6/19・件数条件7/19・拡張7/19。[前週凍結評価](previous-frozen-weekend.json)と[逐次評価](results.json)を区別する。

## 保存予想そのもの：遡及19Rとは別の24R

最新週末の保存標準予想は24R、◎2勝・3着内7頭、勝率8.3%・3着内29.2%、単31.7%・複55.4%。前週12/19–20の37Rは6勝・18好走（48.6%）、単59.5%・複100.8%。今回の好走率は前週より−19.48pt。ただし異なるレース集合であり、モデルの因果的な改善/悪化推定ではない。

さらに12/26分11Rは12/27の17:56日本時間、12/27分13Rは当日17:58日本時間に作成された記録。発走前を確認できる保存予想は0Rで、**これは事後保存スコアの成績集計であり、実時間の予想成績ではない。** ファイルの`same-day-preoff-unverified`分類は日付だけで判定する旧定義を維持しており、発走前と読み替えない。[保存日時・選択・精算](saved-snapshots.json)。全期間の保存標準252Rは41勝・98好走（38.9%）、単71.8%・複73.0%だが、これも発走前保証のある成績ではない。

## 累積154Rと前週差を分ける

{cumulative}

累積標準の複勝払戻16,110円のうち、最大は12/13中山8Rリアルショットの3,480円（21.6%）。その1Rを除くと153R・82.5%となる。累積104.6%も安定した収益と判断しない。

固定標準は前週53/135（39.26%）→今回59/154（38.31%）、−0.95pt。ただし分解すると、同じ前週135Rを現在資料で再構成しただけで54/135（40.00%）へ+0.74pt、その後に新週末5/19を追加して−1.69ptとなった。データ更新効果と追加集団の違いを採点改善と混ぜない。[同一対象比較](comparison.json)。

前週135R上で標準の選択が変わったのは5R、救済2・喪失1で純増1好走。複勝100.37%→101.48%。対象の結果は不変、入力の回顧評価や紐付け等の更新に伴う遡及差であり、新しい運用ルールの効果ではない。[入力変化・各変更馬](input-drift.json)。

## 六要素・重み・適性加点

{contrib}

標準化ロジスティック係数。前週は12/20直前、今回は12/27直前で学習集合が違う。アプリの整数重みは全て3のまま。除外効果は同じ154Rでその直接列だけ除いて再学習した差で、派生する適性加点を残す定義を維持。競馬場適性の除外で4件好走が増えたが、相関・多重比較・他因子への代替があり、因果効果や競馬場適性不要の結論ではない。

前週から引き継いだ重み案も同じ条件で比較し、新週末を見て重みを決め直していない。

{weights}

今週高かった総合6案/ラップ6案の151.1%も、同じ高配当1Rを含む探索値。前週の適性加点半分案は累積好走63/154と標準59より多いが、複回収率74.3%と標準104.6%を下回るため即採用しない。過去学習内の時系列検証で重みを選ぶ方式も今週5/19・複52.1%。本番重み変更なし。

## 休養・脚質×展開・条件替わり・件数

{newtable}

実際の前走を確認できたのは664/2,500行（26.6%）。最新19Rの256行は全て前走未確認であり、休養・前走からの条件替わりの直近上積み0は「無効」ではなくデータ不足。回顧の直前日を前走日に置き換えたり、欠測を休養なしとしたりしない。

脚質の相対位置は814/2,500行（32.6%）、過去ラップからのペース仮説は1,782行（71.3%）。脚質×ペース追加は累積で救済11・喪失15、−2.60pt、日単位95%区間−6.55〜+1.67pt。今回のモデルでは改善を確認できない。ターゲットの実際のペースは入力していない。

芝/ダート→距離帯→競馬場と正確な距離の順に集計したが、初期学習40R・時系列評価20Rの両条件を満たす細分類は0。件数不足を隠してコース別重みを採用しない。

{sampletable}

1〜2件群の成績は低いが、6件以上が3〜5件より良いわけでもない。条件・クラス・馬の能力などの交絡を含むため、回顧1件の馬の自動除外や一律減点の根拠とはしない。回顧件数と成績の対応も[results.json/sampleCountAssociation](results.json)へ保存し、件数を増やすことの因果効果とは呼ばない。

## 仮説・改善候補・次回

[承認ID付き改善候補](hypotheses.json)はPR-20261228-001〜005。自動反映しない。新規の必要事項は、事前の入力/オッズ/推奨時刻を固定すること、前走日欠測の解消、凍結モデルで次の本当に新しい結果を追うこと。これまでの全件探索で既に評価した最新週末を、新規の未使用テストと再表示しない。

次週向けの3推定器は193Rで学習し、[fitted-models-for-next-week.json](fitted-models-for-next-week.json)に12/27までとして凍結した。次の実開催・公開結果が出たら学習せず先に評価する。原文/評価/予想は研究用に上書きしない。公開diagnosisReview31文書は事後点検だけに保存し、予測特徴量に入れない。未承認の回顧評価・紐付け準備も適用しない。

再実行：`node build-dataset.cjs` → `python run-study.py` → `python compare-weeks.py` → `python validate-study.py` → `python write-report.py`。データはdataset.json.gzで保存。日付を跨ぐ学習分離、元モデルの未再学習、入力/コードSHA256、前週成果不変、CSVからの払戻と指標再計算を検証済み。

[当週・累積指標](results.json)／[追加raceIdと前週比較](comparison.json)／[データ版](source-provenance.json)／[検証](validation.json)。DB接続・読み取り・書き込み0、課金・本番変更0。
'''
(P/'README.md').write_text(text)
hyp=[{'id':'PR-20261228-001','title':'前週凍結の件数条件付きモデルを次の新規開催でも継続比較','evidence':'今回19Rは3着内7、標準5。ただし複回収70.5%<126.8%、サンプル少数で優劣未確定。','status':'awaiting-user-approval','productionChange':False},{'id':'PR-20261228-002','title':'前走日が不明な最新256行の欠測を解消するまで休養効果を結論にしない','evidence':'累積既知664/2500、最新週末0/256。','status':'awaiting-user-approval','productionChange':False},{'id':'PR-20261228-003','title':'脚質×事前展開の上積みは未確認として固定追跡','evidence':'累積救済11/喪失15、好走率差-2.60pt。','status':'awaiting-user-approval','productionChange':False},{'id':'PR-20261228-004','title':'直接因子の除外比較と派生ボーナスを区別して競馬場適性を再点検','evidence':'同154Rの直接列除外で+4好走、因果的不要論とは別。','status':'awaiting-user-approval','productionChange':False},{'id':'PR-20261228-005','title':'発走前の予想・オッズ・推奨の時刻を固定保存する設計を検討','evidence':'最新保存予想24Rの発走前確認0。確定払戻を事前オッズに代用しない。','status':'awaiting-user-approval','productionChange':False}];(P/'hypotheses.json').write_text(json.dumps(hyp,ensure_ascii=False,indent=2)+'\n')
latest={'run':'20261228','report':'20261228/README.md','previousRun':'20261221','newWeekendRaces':19,'newWeekendDates':['20261226','20261227'],'missingWeekendDates':[],'publicUnrecordedRaceSlots':['20261226中山10R','20261227阪神5R'],'addedTotalRaces':19,'cumulativeRaces':193,'testRaces':154,'trainingOnlyRaces':39,'savedSnapshotRaces':24,'savedSnapshotPlaces':7,'newGloballyUnseenRaces':0,'weekendLabelUnseenForDec21FrozenEstimators':True,'weekendPreviouslyUsedInAllDataExploration':True,'nextFrozenModel':'20261228/fitted-models-for-next-week.json','dbReads':0,'dbWrites':0};(P.parent/'latest.json').write_text(json.dumps(latest,ensure_ascii=False,indent=2)+'\n')
parent=P.parent/'README.md';s=parent.read_text().replace('[最新：2026/12/21](20261221/README.md)','[最新週次：2026/12/28](20261228/README.md)');note='[12/28週次：12/26–27追評価](20261228/README.md)。週次に19R追加、累積193R/時系列154R。前週凍結モデルは19Rで5〜7好走。全件探索では既出の週末で真の新規未使用データ0。保存予想24Rは2勝7好走（29.2%）、発走前確認0。DB/本番変更0。';s=s.replace(note,'').rstrip()+'\n\n'+note+'\n';parent.write_text(s)
summary={'run':'20261228','newWeeklyRaces':19,'newGlobalUnseenRaces':0,'cumulativeRaces':193,'testRaces':154,'weekendDates':['20261226','20261227'],'savedWeekend':r['savedSnapshotMetrics']['weekend']['all'],'previousSavedWeekPlaceRateDeltaPP':c['savedWeekComparison']['placeRateDifferencePP'],'baselineCumulative':cum['score'],'samePrevious135RPlaceRateDeltaPP':c['sameRaceComparison']['score']['placeRateDifferencePP'],'baselineWeek':week['score'],'previousFrozenWeek':f['models'],'productionChanges':0,'dbReads':0,'dbWrites':0};(P/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print('weekly report and index written')
