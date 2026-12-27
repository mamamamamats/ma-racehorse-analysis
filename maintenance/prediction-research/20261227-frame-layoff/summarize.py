import json,pathlib,gzip,collections,hashlib,subprocess,datetime,importlib.metadata
import numpy as np,pandas as pd
P=pathlib.Path;O=P(__file__).parent;ROOT=O.resolve().parents[2];load=lambda p:json.loads(P(p).read_text());save=lambda n,x:(O/n).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n');r=load(O/'results.json');ledger=load(O/'pick-ledger.json');df=pd.DataFrame(json.loads(gzip.decompress((ROOT/'maintenance/prediction-research/20261227-small-sample/dataset.json.gz').read_bytes()))['rows']);old=pd.DataFrame(load(ROOT/'maintenance/prediction-research/20261221/dataset.json')['rows']);ootIds={x['raceId'] for x in ledger if x['period']=='all_oot' and x['method']=='score'}
def tops(d):return d[d.race_id.isin(ootIds)].sort_values(['race_id','score','num'],ascending=[True,False,True]).groupby('race_id').head(1).set_index('race_id')
a=tops(old);b=tops(df);assert set(a.index)==set(b.index);drift={'sameTargetRaces':len(a),'previousCurrentGradeBaselinePlaces':int(a.y.sum()),'newCurrentGradeBaselinePlaces':int(b.y.sum()),'changedTopRaces':[{'raceId':i,'oldHorse':a.loc[i,'name'],'newHorse':b.loc[i,'name'],'oldPlace':int(a.loc[i,'y']),'newPlace':int(b.loc[i,'y'])} for i in a.index if a.loc[i,'num']!=b.loc[i,'num']],'interpretation':'Source/review corrections, not a scoring-rule improvement'};save('input-drift.json',drift)
paired={}
for period in ['all_oot','latest_weekend_frozen']:
 base={x['raceId']:x for x in ledger if x['period']==period and x['method']=='score'};paired[period]={}
 for method in ['penalty_count','penalty_missing','penalty_both']:
  new={x['raceId']:x for x in ledger if x['period']==period and x['method']==method};assert set(base)==set(new);days=collections.defaultdict(lambda:[0,0]);gain=loss=changed=0
  for k,x in base.items():
   delta=new[k]['place']-x['place'];gain+=delta==1;loss+=delta==-1;changed+=x['num']!=new[k]['num'];days[x['date']][0]+=1;days[x['date']][1]+=delta
  vals=np.array(list(days.values()));ci=None
  if len(vals)>=3:
   idx=np.random.default_rng(17).integers(0,len(vals),(2000,len(vals)));est=vals[:,1][idx].sum(axis=1)/vals[:,0][idx].sum(axis=1)*100;ci=[float(x) for x in np.quantile(est,[.025,.975])]
  paired[period][method]={'gainedPlace':int(gain),'lostPlace':int(loss),'changedPicks':int(changed),'placeDiffPP':float((gain-loss)/len(base)*100),'dayBootstrap95PP':ci}
save('penalty-paired.json',paired)
train=df[df.date<'20261219'];save('frozen-weekend-training.json',{'trainThrough':max(train.date),'trainRaceIds':sorted(train.race_id.unique()),'testDates':['20261219','20261220'],'testRaceIds':sorted({x['raceId'] for x in ledger if x['period']=='latest_weekend_frozen'}),'notFreshHoldout':True})
audit=load(O/'frame-source-audit.json');periodpairs=[x for x in audit if '2026/10/1' in x['date']];save('frame-audit-summary.json',{'allSavedSourcePairs':len(audit),'allDiscrepancies':sum(not x['matches'] for x in audit),'studyPeriodOverlappingPairs':len(periodpairs),'studyPeriodDiscrepancies':sum(not x['matches'] for x in periodpairs),'scope':'Saved result-check samples, not a random sample or a full frame audit'})
# Surface and distance diagnostics use whole races, never rank against a reduced field.
features=df.set_index(['race_id','num']);subgroups={}
for name,predicate in [('turf',lambda x:x['surface']=='芝'),('dirt',lambda x:x['surface']=='ダート'),('sprint_le1400',lambda x:x['distance']<=1400),('mile_1500_1900',lambda x:1500<=x['distance']<=1900),('long_ge2000',lambda x:x['distance']>=2000)]:
 ids={row.race_id for _,row in df.iterrows() if predicate(row)}&ootIds;subgroups[name]={'races':len(ids),'meetsDescriptive20RThreshold':len(ids)>=20,'methods':{}}
 for method in ['context_counts_baseline','plus_post_position','plus_layoff','plus_both']:
  xs=[x for x in ledger if x['period']=='all_oot' and x['method']==method and x['raceId'] in ids];subgroups[name]['methods'][method]={'races':len(xs),'wins':sum(x['win'] for x in xs),'places':sum(x['place'] for x in xs)}
save('subgroups.json',subgroups)
# Distribution table is associations only; do not turn undefined gaps into ordinary runners.
frameCov=r['coverage'];meta={'python':__import__('sys').version,'numpy':np.__version__,'pandas':pd.__version__,'scikit-learn':importlib.metadata.version('scikit-learn'),'createdAtUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'dbReads':0,'dbWrites':0};save('environment.json',meta)
f=lambda x:'—' if x is None else f'{x:.1f}'
labels={'score':'現行スコア','penalty_count':'回顧1件−0.25／2件−0.10点','penalty_missing':'不足因子1つ−0.05点','penalty_both':'上の2案を併用','context_counts_baseline':'比較用：6因子＋件数・条件モデル','plus_post_position':'同じモデル＋馬番の内外','plus_layoff':'同じモデル＋休養情報','plus_both':'同じモデル＋両方'}
def line(k,v):return f"|{labels[k]}|{v['races']}|{v['wins']}|{v['places']}|{f(v['placePct'])}%|{f(v['winROI'])}%|{f(v['placeROI'])}%|\n"
text='''# 小幅なスコア補正・枠の内外・休み明け（2026/12/27）

**不足因子への0.05点補正は継続検証候補。ただし最新の保存予想では元が同点だった1レースだけの変化。枠の内外・休み明けは、安定した改善をまだ確認できない。本番式・保存予想・DBは変更しない。**

ユーザー依頼：スコアの評価を若干制限し、枠・休み明けを検証したい。開始前に[plan.json](plan.json)へ案を固定し、結果を見てから減点幅を調整していない。3つの小幅補正案は候補を消さず、順位比較用の点数だけ控えめにする。過去に結果を見た期間なので、新しい未使用テストではなく探索研究。

## 対象・限界

[直前の件数点検](../20261227-small-sample/README.md)と同じ公開資料を使用。予想・結果が公開されている最新週末は12/19–20。12/26–27は出馬表のみで結果追加0件、今回もその週末の結果検証は未実施。DB接続/読書0、外部有料APIなし。

遡及集計は174R・2,244頭。各開催日より前のレースだけを特徴量とし、学習は36R以上かつ3開催日以上から開始。時系列テスト135R・1,764頭、14開催日。各日について前日までで再学習する方式と、12/13までの150Rで固定して12/19・20の24Rを評価する方式を分離。現在の承認修正済み回顧で作る遡及評価であり、当時の入力再現ではない。前回週次のモデル/係数を上書きせず、比較用モデルをこの研究内で学習した。

同じ135Rで、12/21研究時の標準は53好走、現在の入力では54好走。これは回顧評価修正等の入力差による1頭増で、今回の減点案の効果ではない。[入力差](input-drift.json)。

保存予想の別集計は12/12–13の40Rと12/19–20の37R（本命取消は全方式で除外）。保存時点の因子・件数・点数を使用。保存は当日夜のため、発走前の実時間成績とは扱わない。保存予想37Rと80%採点カバー等の条件がある遡及24Rは別母集団。

## 1. 強い除外ではなく、小幅な減点

- 件数補正：評価材料1件なら−0.25点、2件なら−0.10点、3件以上は0。保存予想はrunningStyle.total（F込みの保存回顧総数）、遡及集計は日付確認できる非F回顧件数を使用するため、両者は同じ件数定義ではない。未記録の件数は勝手に1件としない。
- 不足因子補正：総合・競馬場・距離・馬場・調子・ラップの6項目のうち、採点不能1つにつき−0.05点。採点可能馬で最大−0.25点。0点のD評価は「欠測」ではなく有効値として残す。
- 併用：上記の和。レースレベル加点や適性加点の計算は変更しない。ハードな上限・対象馬除外はしない。

### 保存予想：12/19–20の同じ37R

|案|R|1着|3着以内|3着内率|単回収率|複回収率|
|---|---|---|---|---|---|---|
'''
for k,v in r['savedForecastPenalties']['latest'].items():text+=line(k,v)
text+='''
不足因子案は寒椿賞のマルモリマイベスト（4着）→デザートキャンドル（1着）の1レースだけ変更。元の総合点は両馬とも4.35で、採点できた因子の数によるわずかな差で入れ替わった。1レースだけの変化なので、51.4%を将来の期待精度としない。

件数補正はレッドシーカー（1着）→サトノフルーク（3着）で勝利を1つ落とす。スイミーユニバンス（7着）→マウンテンバローズ（4着）は改善しても3着内には届かない。前週40Rはどの小幅補正でも本命は同じで、10勝20好走・複回収率85.3%のままだった。[保存予想の全選択](saved-penalty-picks.json)。

### 修正済み回顧からの遡及：同じ135R

|案|R|1着|3着以内|3着内率|単回収率|複回収率|
|---|---|---|---|---|---|---|
'''
for k in ['score','penalty_count','penalty_missing','penalty_both']:text+=line(k,r['metrics']['all_oot'][k])
ci=paired['all_oot']['penalty_missing']['dayBootstrap95PP'];text+=f"\n不足因子案の差は+2好走（+1.48pt）、開催日単位ブートストラップ95%区間 {ci[0]:.2f}〜{ci[1]:.2f}pt。直近24Rだけでは全案とも11好走で増加なし。[同一raceIdの差分](penalty-paired.json)。小幅案を複数試しているため、多重比較・過去期間への適合に注意し、新しい未使用週で事前固定して確認する。\n"
text+='''
## 2. 枠の内外：まずデータの意味を分ける

保存済みスポーツナビ結果の生応答gzipとSHA256を再利用し、55頭分の出馬表枠を照合。17件で相違があったが、今回の研究期間に重なる23頭分（10/11・10/12）は一致していた。17件を今回135Rのエラー率とみなさない。[照合明細](frame-source-audit.json)。未照合の枠番を正しいと決めず、枠の自動修正も行わない。

予測比較には枠番1〜8を使わず、実際の馬番を出馬表の最大馬番で正規化した `(馬番−1)/(最大馬番−1)` を使う。取消後の残存頭数で計算しない。内/中/外は3分割。芝ダート・短距離/長距離との交互作用も追加。これはゲートの相対的な内外の検証で、特定の競馬場の「1枠が良い」という結論ではない。

|現行スコア本命の馬番位置|R|3着以内|3着内率|
|---|---|---|---|
'''
for k,label in [('inner','内'),('middle','中'),('outer','外')]:
 x=r['associations']['post'][k]['standardTop'];text+=f"|{label}|{x['races']}|{x['places']}|{x['placePct']:.1f}%|\n"
text+='''
この単純集計は競馬場・距離・能力・人気等の違いを含み、枠の因果効果ではない。外側の回収率には前回研究でも注意した高配当1件の影響があるため、一律の外枠加点を提案しない。

## 3. 休み明け：最後の回顧日を前走日にしない

前走日は、保存済みの完全な公式履歴と本人の対象レースの日付・コース・着順を照合して得たものだけを使う。回顧がない期間や、不完全な第三者履歴から休養期間を作らない。日数のlog(1+日数)、3暦月/6暦月以上のフラグを検証。前走日不明は欠測として補完＋欠測表示し、通常間隔と同一分類にしない。

全2,244頭で前走確認済み664頭（29.6%）、時系列テストでは343/1,764頭（19.4%）。レース内の8割以上の前走が判明しているテストは7Rだけ。**直近12/19–20は確認済み0頭なので、直近週末に休み明け補正が効くかはまだ検証できていない。**

|前走間隔|確認済み採点馬|3着以内|現行本命|本命3着以内|
|---|---|---|---|---|
'''
for k,label in [('under28days','28日未満'),('28days-under3months','28日以上〜3暦月未満'),('3-6months','3〜6暦月'),('6+months','6暦月以上'),('unknown','前走日不明')]:
 x=r['associations']['layoff'][k];text+=f"|{label}|{x['allScored']['observations']}|{x['allScored']['places']}|{x['standardTop']['observations']}|{x['standardTop']['places']}|\n"
text+='''
3暦月以上の本命は4頭しかいない。4頭とも3着外でも、その件数だけで一律減点を決めない。前走履歴が判明しやすい馬への偏りもある。

## 4. 同じ比較モデルに枠・休養を追加

6因子＋件数＋加点＋距離・頭数、競馬場/芝ダート/馬場/クラスをそろえ、標準化ロジスティック（C=0.1）で比較。前処理は学習データだけで実施。これはアプリの現行スコアそのものではなく、要素を加える効果を分ける研究モデル。

|モデル|R|1着|3着以内|3着内率|単回収率|複回収率|
|---|---|---|---|---|---|---|
'''
for k in ['context_counts_baseline','plus_post_position','plus_layoff','plus_both']:text+=line(k,r['metrics']['all_oot'][k])
text+='\n'
for k,label in [('plus_post_position','馬番内外'),('plus_layoff','休養'),('plus_both','両方')]:
 x=r['metrics']['all_oot']['paired'][k];ci=x['dayBootstrap95PP'];text+=f"- {label}の差：{x['placeDifferencePP']:+.2f}pt、開催日単位95%区間{ci[0]:+.2f}〜{ci[1]:+.2f}pt。\n"
text+='''
いずれも区間が0をまたぎ、改善は確定しない。直近24Rを12/13までで固定したモデルで評価すると、比較用9好走→内外追加8好走、休養追加8好走、両方8好走。休養情報は週末全件欠測のため、この差は休み明けの直接効果を示さず、学習で他の係数が変わった影響も含む。芝/ダート・距離帯別の十分な件数がある診断は[subgroups.json](subgroups.json)に保存したが、条件専用の重みは作らない。

## 判断・次回

|研究候補ID|候補|判断|
|---|---|---|
|PR-20261227-FL01|不足因子1つにつき−0.05点|事前固定で次の新しい結果を確認。今回は未採用|
|PR-20261227-FL02|1件−0.25／2件−0.10点|勝ち馬を落とす例あり、単純な件数減点は保留|
|PR-20261227-FL03|ゲート内外と条件の交互作用|改善未確定。枠番の照合を拡充|
|PR-20261227-FL04|正確な前走日と3/6暦月休養|直近週末の実前走日を先に確認、欠測を休養扱いしない|

[12/20までで学習した4モデル](models-frozen-for-next-results.json)を次回用に固定保存し、JSONから再計算した確率と学習器の一致を確認した。これは研究内の凍結モデルで、前回週次モデルやアプリを置き換えない。

新しい12/26–27の公開予想・結果・確定払戻がそろったら、今回の減点幅と特徴量を変えず評価する。これらの日は現時点で結果未使用だが、公開される前にアプリへ採用はしない。新しいラベルを見た後で幅を選び直した場合は、さらに次週を独立検証にする。真の発走前保存時刻を確認できるものと、当日夜の保存/現在修正評価による遡及を分ける。

再現：`python maintenance/prediction-research/20261227-frame-layoff/study.py` → `python maintenance/prediction-research/20261227-frame-layoff/summarize.py` → `python maintenance/prediction-research/20261227-frame-layoff/validate.py`。研究ファイルだけを保存し、本番スコア・予想・DB変更0件。
'''
(O/'README.md').write_text(text)
