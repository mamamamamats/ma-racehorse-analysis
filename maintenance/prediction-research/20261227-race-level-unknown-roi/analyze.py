"""Reframe fixed threshold trials: unknown prior races, favorite changes, settlement ROI.
No refitting, threshold tuning, new historical input, or application/DB mutations.
"""
import pathlib,json,hashlib,gzip,collections,math
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];S=P.parent/'20261227-race-level-min-cohort'
def load(p):return json.loads(pathlib.Path(p).read_text())
def clean(x):
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,list):return [clean(v) for v in x]
 if isinstance(x,np.integer):return int(x)
 if isinstance(x,np.bool_):return bool(x)
 if isinstance(x,(float,np.floating)) and not math.isfinite(x):return None
 return x
def save(n,x):(P/n).write_text(json.dumps(clean(x),ensure_ascii=False,indent=2,allow_nan=False)+'\n')
policy={'userCorrection':'比較件数不足は0点評価ではなく不明。平均の分子・分母から除外する。3着内率より◎の外れ回避/的中喪失と回収率・払戻寄与を優先する。','methods':['min50_exclude','min100_exclude'],'unknownSemantics':{'lowNRun':'unknown; excluded from numerator and denominator','noEligibleRuns':'raceLevelPoint=null, computedBonus=null, display unavailable; no race-level term in total score; keep other score components','scoreIncrease':'A higher mean among remaining eligible runs is valid, not classified as an error or adverse side effect.'},'evaluation':'Actual confirmed win/place settlement; one 100 yen bet per race per bet type evaluated separately. Do not substitute finish<=3 for a paid place ticket.','sourceResearch':'20261227-race-level-min-cohort','productionChanges':0,'dbReads':0,'dbWrites':0};save('policy.json',policy)
sourceFiles=['pick-ledger.json','rows.json','plan.json','targets.json','metrics.json','provenance.json','validation.json'];ledger=load(S/'pick-ledger.json');results=[];events=[];investment=100
for period in ['strict_saved','strict_latest_weekend','strict_older_weekends','all_level_replay']:
 a={r['race_id']:r for r in ledger if r['period']==period and r['method']=='baseline'}
 for method in policy['methods']:
  b={r['race_id']:r for r in ledger if r['period']==period and r['method']==method};assert set(a)==set(b);pairs=[]
  for rid in sorted(a):
   x,y=a[rid],b[rid];changed=x['num']!=y['num'];r={'period':period,'method':method,'race_id':rid,'date':x['date'],'venue':x['venue'],'race_name':x['race_name'],'race_number':x['race_number'],'changedFavorite':changed,'before':{k:x[k] for k in ['num','name','finish','score','saved_level_bonus','trial_bonus','trial_score','win_payout','place_payout']},'after':{k:y[k] for k in ['num','name','finish','score','saved_level_bonus','trial_bonus','trial_score','win_payout','place_payout']}}
   for kind in ['win','place']:
    before=x[kind+'_payout'];after=y[kind+'_payout'];assert before is not None and after is not None
    r[kind+'Delta']=after-before;r[kind+'RescuedMiss']=before==0 and after>0;r[kind+'LostHit']=before>0 and after==0;r[kind+'BothHit']=before>0 and after>0
   pairs.append(r)
   if changed:events.append(r)
  result={'period':period,'method':method,'races':len(a),'changedFavorites':sum(r['changedFavorite'] for r in pairs),'perBetStakeYen':investment,'sameRacesAndInvestment':True}
  for kind in ['win','place']:
   before=sum(r['before'][kind+'_payout'] for r in pairs);after=sum(r['after'][kind+'_payout'] for r in pairs);stake=len(pairs)*investment;deltas=[r[kind+'Delta'] for r in pairs];positive=sorted([r for r in pairs if r[kind+'Delta']>0],key=lambda r:r[kind+'Delta'],reverse=True);negative=sorted([r for r in pairs if r[kind+'Delta']<0],key=lambda r:r[kind+'Delta'])
   stats={'baselineHits':sum(r['before'][kind+'_payout']>0 for r in pairs),'trialHits':sum(r['after'][kind+'_payout']>0 for r in pairs),'rescuedMisses':sum(r[kind+'RescuedMiss'] for r in pairs),'lostHits':sum(r[kind+'LostHit'] for r in pairs),'bothHitAndChanged':sum(r[kind+'BothHit'] and r['changedFavorite'] for r in pairs),'investmentYen':stake,'baselineReturnYen':before,'trialReturnYen':after,'returnDifferenceYen':after-before,'baselineNetYen':before-stake,'trialNetYen':after-stake,'baselineROI':before/stake*100,'trialROI':after/stake*100,'roiDifferencePP':(after-before)/stake*100,'positiveContributionYen':sum(x for x in deltas if x>0),'negativeContributionYen':sum(x for x in deltas if x<0),'largestPositiveCase':None if not positive else {k:positive[0][k] for k in ['race_id','date','venue','race_name',kind+'Delta']},'largestNegativeCase':None if not negative else {k:negative[0][k] for k in ['race_id','date','venue','race_name',kind+'Delta']},'deltaExcludingLargestPositive':sum(deltas)-(positive[0][kind+'Delta'] if positive else 0)}
   day=pd.DataFrame([{'date':r['date'],'delta':r[kind+'Delta']} for r in pairs]).groupby('date').agg(n=('delta','size'),delta=('delta','sum'))
   if len(day)>=3:
    idx=np.random.default_rng(17).integers(0,len(day),(4000,len(day)));v=day.delta.to_numpy()[idx].sum(axis=1)/day.n.to_numpy()[idx].sum(axis=1);stats['dateBootstrap95ROIDifferencePP']=[float(x) for x in np.quantile(v,[.025,.975])]
   result[kind]=stats
  results.append(result)
# Express no available level as null, never D or a zero ability rating.
rows=load(S/'rows.json');unknown=[]
for r in rows:
 for method in policy['methods']:
  n=r[method+'_runs'];bonus=r[method+'_bonus'];unknown.append({'race_id':r['race_id'],'date':r['date'],'num':r['num'],'name':r['name'],'method':method,'strictSavedMatch':r['strict_race_match'],'baselineEligibleRuns':r['reconstructed_level_count'],'qualifiedRuns':n,'unknownRuns':r['reconstructed_level_count']-n,'unknownReason':('no_baseline_level_evidence' if r['reconstructed_level_count']==0 else 'all_reference_cohorts_below_min' if n==0 else None),'raceLevelStatus':'known' if n else 'unknown','raceLevelPoint':bonus/.75 if n else None,'computedBonus':bonus if n else None,'arithmeticScoreContribution':bonus if n else 0,'trialTotal':r['score']-r['saved_level_bonus']+bonus,'savedScore':r['score']})
save('results.json',results);save('favorite-return-events.json',events);pd.DataFrame(unknown).to_csv(P/'unknown-level-status.csv.gz',index=False,compression={'method':'gzip','mtime':0})
save('source-provenance.json',{'inputs':[{'path':str((S/f).relative_to(R)),'sha256':hashlib.sha256((S/f).read_bytes()).hexdigest()} for f in sourceFiles],'sameFrozenResearchData':True,'newRacesAdded':0,'noRetuning':True,'dbReads':0,'dbWrites':0,'productionChanges':0})
# Standalone report centered on settlement returns, preserving previous analyses as history.
labels={'min50_exclude':'50件未満を不明として除外','min100_exclude':'100件未満を不明として除外'}
text='''# レース加点：比較不足を「不明」として平均から外し、◎と回収率で比較

ユーザー訂正を受け、**比較不足の元レースは0点ではなく不明として、平均の分子・分母から外す**。前回の「0点・母数維持」を第一候補とする提案を更新する。残った適格走だけの平均が上がるのは正しい計算結果であり、加点増加を副作用や誤りとして扱わない。

すべて不明の場合はレースレベル点・算出ボーナスをnull/未評価と表示する設計。Dや0点の能力評価ではない。その要素を合計へ足さず、他の基礎点・適性点は維持する。馬の個別回顧評価や本文は変更しない。**今回は研究の整理であり、アプリの表示・式・保存予想は未変更。**

## 比較方法

[前回の固定試算](../20261227-race-level-min-cohort/README.md)のうち平均除外案を再集計。新しい係数調整・対象追加はしていない。保存レース加点と採点走数を全評価馬で再現できた60Rを中心とし、最新12/26–27の24Rはその内数として別表示。再現差の残る41Rは保存版比較へ混ぜず、101Rのレース加点再構成比較は参考に分離する。

◎へ各100円の単勝/複勝を買う想定を**それぞれ独立**して評価。実際の買い目構成や投資額の運用実績を復元したものではない。外れ→的中/的中喪失は確定払戻>0で判定し、着順3位以内だけを複勝的中と決めない。

'''
for period,title in [('strict_latest_weekend','最新12/26・27：24R'),('strict_saved','保存加点を再現した全60R'),('all_level_replay','参考：レース加点を再構成した101R')]:
 rr=[x for x in results if x['period']==period];n=rr[0]['races'];text+='## '+title+'\n\n| 方式 | ◎変更 | 単勝救済/喪失 | 単回収率 | 単払戻増減 | 複勝救済/喪失 | 複回収率 | 複払戻増減 |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n'
 base=rr[0];text+=f"| 基準 | — | — | {base['win']['baselineROI']:.2f}% | — | — | {base['place']['baselineROI']:.2f}% | — |\n"
 for x in rr:text+=f"| {labels[x['method']]} | {x['changedFavorites']} | {x['win']['rescuedMisses']}/{x['win']['lostHits']} | {x['win']['trialROI']:.2f}% | {x['win']['returnDifferenceYen']:+,}円 | {x['place']['rescuedMisses']}/{x['place']['lostHits']} | {x['place']['trialROI']:.2f}% | {x['place']['returnDifferenceYen']:+,}円 |\n"
 text+='\n救済＝元の◎が外れ、試算◎が的中。喪失＝元の◎が的中、試算◎が外れ。同じ的中でも配当額が変わるケースは払戻差に含む。\n\n'
 if period=='strict_latest_weekend':text+='100件案は単勝の外れ◎を2件救い、勝ち◎の喪失0。阪神カップのルガル10着→ダイヤモンドノット1着（単勝+220円）、フォーチュンカップのイージーライダー8着→サーディンラン1着（単勝+380円）。複勝では4件救済・1件喪失。\n\n'
 if period=='strict_saved':text+='100件案は単勝を2件救う一方、勝ち◎を3件失った。阪神ジュベナイルFの−270円、12/19阪神の−320円、12/20中京のスナークシャラク1着を外した−820円が、救済+600円を上回った。50件案にもこの−820円があり、単勝については採用を支持しない。\n\n'
text+='''## 払戻増加の集中

100件案の全60Rの複勝増分は+1,800円。そのうちグレイトフルSのショウナンハヤナミ6着→ビーオンザカバー2着による+1,570円が87.2%を占め、残り全ケースの純増は+230円。最新24Rも増分+1,940円の80.9%がこの1件。

50件案の全60Rの複勝増分+1,550円は、同じ+1,570円のケースを除くと−20円。単に「複回収率が上がった」だけで汎用的な改善とは判断しない。

[全件の◎入替・配当寄与一覧](FAVORITE-RETURNS.md)では的中改善・的中喪失・両方的中の配当変更・両方外れをすべて掲載する。元と試算の点数・レース加点、確定単複払戻も[JSON](favorite-return-events.json)で保持。

## 判断

比較不足を不明扱いにする設計と、回収率を改善できるかの実測を分ける。平均除外で加点が上がることを抑えるための恣意的な0点化は行わない。一方、100件案の良い1週だけで閾値を決めない。60Rでは単回収率が下がり、複勝の増益は1件へ集中している。

次の検証でも◎の外れ→的中、的中→外れ、払戻差を主指標にする。単勝と複勝は別戦略として扱う。期待値として買えるかには、校正した勝率と**購入判断時のオッズ**が別途必要。確定配当を後から用いて「期待値のある馬だった」と買い対象を選ばない。

## 不明の扱いとデータの限界

- [不明/適格走数とレース点の試算CSV gzip](unknown-level-status.csv.gz)。全走不明は`raceLevelPoint`/`computedBonus`が空欄、状態`unknown`。合計式上の寄与0と、評価0点を区別する。
- 元の0点走が**十分な比較件数で評価されたD等**なら従来通り平均へ含める。「比較不足の不明」と混同しない。Fの能力評価除外や重複/競合処理も従来と同じ。
- CSVの`unknownRuns`は従来の有効な加点対象走の中で、新基準の件数に足りない走数。F・競合・従来から比較5件未満などで対象外の走まで推測して数えていない。Nはその馬の回顧数ではなく、各過去レースの同競馬場・芝ダート・距離・馬場状態のラップ比較件数。50/100ちょうどは適格。
- 保存版比較60Rは、集約レース加点と採点走数の再現一致を確認した集合。当時の元走別Nが保存されていないため完全な入力復元の証明ではない。41Rの再現差は前回記録に残している。
- 同日/翌日保存を含む後検証であり、実際の発走前の運用成績ではない。複数案・既出結果の再利用を含む探索。少ない開催日・1件への集中に注意して次の未使用期間で検証する。
- 回顧評価・本文・紐付け・他のスコア・公開データ・本番式を変更していない。Firestore接続・読み書き0。

再現：`python maintenance/prediction-research/20261227-race-level-unknown-roi/analyze.py` → `python maintenance/prediction-research/20261227-race-level-unknown-roi/validate.py`。
'''
(P/'README.md').write_text(text)
lines=['# ◎の入替と単勝・複勝払戻の寄与','','各レース100円ずつの単勝/複勝を別々に比較。60Rと最新24Rは重複する。','', '| 集合 | 基準 | 日付・場R | レース | 元◎（着順） | 試算◎（着順） | 元→試算の単払戻 | 単差 | 元→試算の複払戻 | 複差 |','| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |']
for e in events:
 if e['period'] not in ['strict_saved','strict_latest_weekend']:continue
 a,b=e['before'],e['after'];finish=lambda x:'中止等' if x['finish'] is None else str(int(x['finish']))+'着'
 lines.append(f"| {e['period']} | {'50' if e['method']=='min50_exclude' else '100'}件 | {e['date']} {e['venue']}{e['race_number']}R | {e['race_name']} | {a['name']}（{finish(a)}） | {b['name']}（{finish(b)}） | {a['win_payout']}→{b['win_payout']} | {e['winDelta']:+d} | {a['place_payout']}→{b['place_payout']} | {e['placeDelta']:+d} |")
(P/'FAVORITE-RETURNS.md').write_text('\n'.join(lines)+'\n')
print(json.dumps(clean([x for x in results if x['period'] in ['strict_latest_weekend','strict_saved']]),ensure_ascii=False,indent=2))
