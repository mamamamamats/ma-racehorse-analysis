from pathlib import Path
import gzip,json,collections,math,hashlib,datetime
import numpy as np
P=Path(__file__).resolve().parent;R=P.parents[2];runs=json.loads(gzip.decompress((P/'settlement-ledger.json.gz').read_bytes()));errors=json.loads(gzip.decompress((P/'payout-errors.json.gz').read_bytes()));data=json.loads(gzip.decompress((P/'study-input.json.gz').read_bytes()));engine='shared-six-race-level-v3';labels={'win':'単勝','place':'複勝','wide':'ワイド','quinella':'馬連'};metrics=[];rng=np.random.default_rng(20261229)
for s in runs:
 ledger=s['ledger'];assert len({r['raceId'] for r in ledger})==len(ledger);balance=50000
 for r in ledger:
  assert r['bankrollBefore']==balance and r['spent']==sum(t['amount'] for t in r['tickets']);assert 0<=r['spent']<=1000
  assert all(t['amount']>=100 and t['amount']%100==0 and t['probability']*t['assumedOdds']>1 for t in r['tickets']);assert r['paid']==sum(t['paid'] for t in r['tickets']);balance+=r['paid']-r['spent'];assert balance==r['bankrollAfter']
 assert s['balance']==balance
 days=collections.defaultdict(lambda:[0,0])
 for r in ledger:days[r['date']][0]+=r['spent'];days[r['date']][1]+=r['paid']
 arr=np.array(list(days.values()));boot=[]
 if s['spent']:
  for i in range(2000):
   sample=arr[rng.integers(0,len(arr),len(arr))].sum(axis=0)
   if sample[0]:boot.append(100*sample[1]/sample[0])
 purchased=[r for r in ledger if r['spent']];largest=max(purchased,key=lambda r:r['paid']) if purchased else None;without=s['spent']-largest['spent'] if largest else 0
 pricedhits=[t for r in ledger for t in r['tickets'] if t['actualHit']];assumedhit=sum(t['amount']*t['assumedOdds'] for t in pricedhits);realhit=sum(t['paid'] for t in pricedhits)
 metrics.append({**{k:v for k,v in s.items() if k!='ledger'},'independentDates':len(days),'dayBlockRoiP025':float(np.quantile(boot,.025)) if boot else None,'dayBlockRoiP975':float(np.quantile(boot,.975)) if boot else None,'roiWithoutHighestPayoutRace':100*(s['paid']-largest['paid'])/without if without else None,'winningPurchasedTickets':len(pricedhits),'assumedReturnForActualWinningTickets':assumedhit,'actualReturnForActualWinningTickets':realhit,'totalPurchasedTickets':sum(len(r['tickets']) for r in ledger),'sumEstimatedTicketHits':sum(t['probability'] for r in ledger for t in r['tickets']),'assumedPayoutRoiOnActualHits':100*assumedhit/s['spent'] if s['spent'] else None,'noPriceObservationForLosingTickets':True,'noCandidateRaces':sum(r['candidates']==0 for r in ledger),'belowUnitOrHeldRaces':sum(r['candidates']>0 and r['spent']==0 for r in ledger),'optimizerHeldRaces':sum(bool(r['allocationHeld']) and r['candidates']>0 for r in ledger)})
error_summary=[]
for eng in sorted({e['engine'] for e in errors}):
 for kind in labels:
  a=[e for e in errors if e['phase']=='chronological' and e['engine']==eng and e['type']==kind];pred=np.array([e['central'] for e in a]);actual=np.array([e['actualOdds'] for e in a]);ratio=pred/actual;baselineMean=np.array([e['baseline']['mean'] for e in a]);baselineMedian=np.array([e['baseline']['median'] for e in a]);logerr=abs(np.log(ratio));error_summary.append({'engine':eng,'type':kind,'samples':len(a),'races':len({e['raceId'] for e in a}),'medianErrorFactor':float(np.exp(np.median(logerr))),'medianPredictedOverActual':float(np.median(ratio)),'within30Percent':float(np.mean((ratio>=.7)&(ratio<=1.3))),'withinFactor2':float(np.mean((ratio>=.5)&(ratio<=2))),'over2x':int(np.sum(ratio>2)),'underHalf':int(np.sum(ratio<.5)),'baselineMeanMedianErrorFactor':float(np.exp(np.median(abs(np.log(baselineMean/actual))))),'baselineMedianMedianErrorFactor':float(np.exp(np.median(abs(np.log(baselineMedian/actual))))),'includesOutsideAppSupport':True,'eligibleInAppSamples':sum(e['eligibleInApp'] for e in a)})
# Verify folds contain no race from the target day, even in payout calibration.
for f in data['folds']:
 assert f['trainThrough']<f['date'];assert not set(f['trainRaceIds'])&set(f['testRaceIds'])
late=collections.Counter()
for r in data['records']:
 try:
  t=datetime.datetime.fromisoformat(r['createdAt'].replace('Z','+00:00'))+datetime.timedelta(hours=9)
  late[(r['engine'],'created_after_target_day' if t.strftime('%Y%m%d')>r['date'] else 'not_proven_preoff')]+=1
 except Exception:late[(r['engine'],'timestamp_missing')]+=1
(P/'metrics.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2)+'\n');(P/'error-summary.json').write_text(json.dumps(error_summary,ensure_ascii=False,indent=2)+'\n');(P/'snapshot-timing.json').write_text(json.dumps([{'engine':e,'status':k,'races':v} for (e,k),v in late.items()],ensure_ascii=False,indent=2)+'\n')
text='''# 条件を緩めた複合購入試算と配当誤差

## 比較条件

最新mainとAGENTS.mdなし、前回の推定配当研究・アプリ計算・公開資料を確認。標準予想255Rを旧152R/現行103Rに分離。公開データから再構成し、Firestore接続・読み書き0、追加HTTP取得0。アプリの初期値・採点式・保存予想は変更しない。

購入判定に使う仮定配当を、現行の低め・中心×70%・80%・90%・100%の5段階で固定した。券種は単勝/複勝/ワイド/馬連。対象頭の上位印への制限なし、候補最大12・1/4ケリー・100円単位切り捨て・上限1,000円を共通とし、当たる買い目を先に選んでいない。各条件は5万円から開始し、実際の払戻で残高を逐次更新。別条件の損益を混ぜない。残額を無理に使わず、100円未満を100円へ底上げしない。割引後倍率は0.1倍単位で切捨て、最低1倍。

**回収率は実確定配当÷購入額。推定配当で精算しない。** 的中組合せの配当がある券種だけ精算し、未取得をハズレにしない。全対象で4券種の確定配当を確認済み。前回の「候補がある53R」と今回の「実際に100円以上配分するR」は異なる。

## 現行モデル：全103Rへの同一データ試算

確率/配当とも同じ103Rで学習した探索結果であり、将来性能の証明ではない。

|条件|購入R|的中R|購入額|実払戻|実回収率|
|---|---:|---:|---:|---:|---:|
'''
def line(s):return '|'+ '|'.join([s['label'],str(s['purchaseRaces']),str(s['hitRaces']),f"{s['spent']:,}円",f"{s['paid']:,}円",f"{s['roiPercent']:.1f}%" if s['roiPercent'] is not None else '購入なし'])+'|\n'
for s in metrics:
 if s['engine']==engine and s['phase']=='same-data':text+=line(s)
text+='''
## 現行モデル：日付順に過去のレースだけで学習した62R

最初の41Rを蓄積した後、12/19・12/20・12/26・12/27の4日/62Rを順次評価。的中率モデルと配当モデルを両方再学習し、配当誤差幅も対象日より前だけから算出。比較資料不足/範囲外は見送り、結果に応じて係数を緩めない。

**これはレース日による時系列診断。保存スコアが実際に発走前に作られたことは未認証で、真の前向き運用成績ではない。** 対象日後に作成されたスコア保存が存在するため、当時利用可能だった予想の実績と称さない。件数はsnapshot-timing.json。全103R試算も残し、除外して良い数字だけ示していない。

|条件|購入R|的中R|購入額|実払戻|実回収率|
|---|---:|---:|---:|---:|---:|
'''
for s in metrics:
 if s['engine']==engine and s['phase']=='chronological':text+=line(s)
text+='''
12/19は配当誤差の内側時系列検証例が20件に達せず、全券種が保留となる。他の日も券種ごとに件数と範囲を確認するので、62R全てで全券種が購入可能なわけではない。`noCandidateRaces` と `belowUnitOrHeldRaces` はmetrics.jsonに分離。

中心100%でも、同じデータへの当てはまり170%に対して日付順診断は43.6%だった。「厳しすぎるだけだから緩めれば改善する」という結果ではない。中心90%の同一データ192%も、日付順では12%で再現しない。成績を見てこの5条件から最良値を選ぶ行為は探索なので、将来に対する優位性としない。

## 旧方式・固定資金による確認

旧方式の152Rも別モデルで試算し、日付順112R/8日を評価。混合して現在モデルの成績を良く見せない。

|旧方式・日付順条件|購入R|的中R|購入額|実払戻|実回収率|
|---|---:|---:|---:|---:|---:|
'''
for s in metrics:
 if s['engine']!=engine and s['phase']=='chronological':text+=line(s)
text+='\n実際の画面のように毎回資金5万円を固定する別診断（chronological-fixed）も実施。全30条件の金額・最大下落額・日単位ブートストラップ・精算台帳は[metrics](metrics.json)と[全購入明細](settlement-ledger.json.gz)。同日順は発走時刻未確認のraceId順であり、実時間の資金運用再現ではない。日ブロック2,000回のROI区間は固定購入明細を再抽出するだけで、再学習不確実性を含まず、現行4日という少数日にも制約がある。\n'
text+='''
## 推定配当のズレ（日付順・現行方式）

買わなかった的中組合せや、表示範囲外の的中例も含める。的中率と配当推定の誤差を混ぜない。実配当が分からない外れ馬券の価格誤差は計算できない。倍率誤差の中央値は exp(median(abs(log(予測/実配当))))、たとえば1.8倍なら実配当の約1/1.8〜1.8倍内に半分程度が入る尺度。

|券種|配当例数|誤差倍率中央値|±30%内|1/2〜2倍内|過大予測2倍超|学習過去の単純中央値だけの誤差倍率|
|---|---:|---:|---:|---:|---:|---:|
'''
for e in error_summary:
 if e['engine']==engine:text+=f"|{labels[e['type']]}|{e['samples']}|{e['medianErrorFactor']:.2f}倍|{e['within30Percent']*100:.1f}%|{e['withinFactor2']*100:.1f}%|{e['over2x']}件|{e['baselineMedianMedianErrorFactor']:.2f}倍|\n"
text+='''
[全配当誤差](payout-errors.json.gz)／[誤差指標](error-summary.json)。以下は日付順の中心100%で購入し実際に的中した例。外れ買い目へ架空の実オッズを割り当てていない。

|日付・レースID|買い目|中心推定|実配当|購入額|実払戻|
|---|---|---:|---:|---:|---:|
'''
for s in runs:
 if s['phase']=='chronological' and s['engine']==engine and s['arm']=='central-100':
  for r in s['ledger']:
   for t in r['tickets']:
    if t['actualHit']:text+=f"|{r['date']} {r['raceId']}|{labels[t['type']]} {'–'.join(map(str,t['numbers']))}|{t['central']}倍|{t['actualOddsIfHit']}倍|{t['amount']}円|{t['paid']:g}円|\n"
text+='''
7.6倍予測に対し1.8倍という過大予測があり、推定配当だけで期待値を判断する危険が実際に出た。一方で6.5倍予測に対し10.4倍という過小予測もある。一律に中心を何割にすれば正しくなる状態ではない。順位・人気を決める市場情報を持たず、同じスコア構成から的中率と配当を別々に学習したズレを「買い得」と誤認し得るという問題も残る。

中心100%の日付順試算は24買い目で、モデル確率を足した的中件数目安7.16件に対し実際の的中は2件。ただし同時的中があるので24独立試行の統計検定とはしない。当たった2買い目が推定配当どおりだったとしても払戻2,820円/購入5,600円＝50.4%。配当誤差を解消するだけで利益化する結果ではなく、的中率推定側の校正とサンプル不足も点検が必要。

## 今回の判断

購入数を増やすこと自体は中心90〜100%で可能。しかし日付順精算が低く、配当誤差も大きいため、アプリの初期値を緩める変更はしない。現行の試験表示・手動中心切替は維持し、同じ検証結果を利益実証として表示しない。

次は配当推定の過大予測・条件付き平均の高配当影響、的中率の校正、市場情報欠如を分けて改善し、今回の結果を見て選んだ設定は次の新規開催で確認する。実価格が得られる場合に必要倍率と比較することは引き続き重要。リアルタイム連携や追加有料取得は今回行っていない。

再現: prepare.py → run.cjs → report.py。研究ファイルのみcommit/push。アプリ・公開JSON・採点式・DB不変。
'''
band_rows=[]
for lo,hi in [(1,3),(3,10),(10,30),(30,float('inf'))]:
 a=[e for e in errors if e['phase']=='chronological' and e['engine']==engine and e['type']=='wide' and lo<=e['actualOdds']<hi]
 band_rows.append({'actualPayoutBand':str(lo)+'–'+(str(hi) if math.isfinite(hi) else 'plus'),'n':len(a),'medianActualOdds':float(np.median([e['actualOdds'] for e in a])),'medianPredictedOdds':float(np.median([e['central'] for e in a])),'medianPredictedOverActual':float(np.median([e['central']/e['actualOdds'] for e in a]))})
(P/'wide-actual-payout-bands.json').write_text(json.dumps(band_rows,indent=2)+'\n')
text+='\n実配当帯で事後分類すると、ワイド3倍未満13件の推定/実配当比中央値は4.22倍、3〜10倍未満63件では2.13倍。30倍以上29件では0.48倍と逆方向。これは実配当で条件付けた事後診断で、平均への回帰も含む。将来の実配当帯は分からないので、そのまま補正係数に使わない。[実配当帯別](wide-actual-payout-bands.json)。\n'
(P/'README.md').write_text(text)
(P/'validation.json').write_text(json.dumps({'runs':len(runs),'budgetAndSettlementAssertions':True,'chronologicalFoldDisjointAssertions':True,'allFourPayoutTypesConfirmed':True,'modelsRefitBeforeEachTargetDate':True,'preoffSnapshotVerified':False,'productionDefaultsChanged':False,'dbReads':0,'dbWrites':0},indent=2)+'\n')
# Standalone scientific plot; no interactive app changes.
import os;os.environ.setdefault('MPLCONFIGDIR',str(R/'.local/matplotlib'));import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig,axes=plt.subplots(1,2,figsize=(10,4))
for ax,kind in zip(axes,['wide','quinella']):
 a=[e for e in errors if e['phase']=='chronological' and e['engine']==engine and e['type']==kind];x=np.array([e['actualOdds'] for e in a]);y=np.array([e['central'] for e in a]);hi=max(x.max(),y.max())*1.1;ax.scatter(x,y,alpha=.55,s=18);ax.plot([1,hi],[1,hi],color='black',linewidth=1);ax.plot([1,hi],[2,2*hi],color='gray',linestyle='--',linewidth=.7);ax.plot([1,hi],[.5,.5*hi],color='gray',linestyle='--',linewidth=.7);ax.set(xscale='log',yscale='log',xlim=(1,hi),ylim=(1,hi),xlabel='Actual settled payout / 100 yen',ylabel='Estimated conditional payout',title=f'{kind}: {len(a)} winning tickets');ax.grid(alpha=.15)
fig.suptitle('Date-ordered diagnostic; scoring snapshots not verified pre-off');fig.tight_layout();fig.savefig(P/'payout-error-scatter.png',dpi=170);plt.close(fig)
(P/'artifact-hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(P.iterdir()) if p.is_file() and p.name!='artifact-hashes.json'},indent=2)+'\n')
print(json.dumps([m for m in metrics if m['engine']==engine and m['phase']=='chronological'],ensure_ascii=False,indent=2));print(json.dumps([e for e in error_summary if e['engine']==engine],ensure_ascii=False,indent=2))
