from pathlib import Path
import gzip,json,hashlib,collections,subprocess,math
P=Path(__file__).resolve().parent;R=P.parents[2];runs=json.loads(gzip.decompress((P/'settlement-ledger.json.gz').read_bytes()));summaries=json.loads((P/'summary.json').read_text());families={'single':'単複中心','one-axis':'1頭軸（単複との混合含む）','two-axis':'2頭軸三連複','wide-box':'軸なしワイドBOX','quinella-box':'軸なし馬連BOX','auto-core':'単複・1頭軸・BOXから選択','auto-with-trio':'2頭軸三連複も含め選択','free':'従来の自由構成'};engine='shared-six-race-level-v3'
for s in runs:
 assert len(s['ledger'])==s['testedRaces'];assert len({r['raceId'] for r in s['ledger']})==s['testedRaces'];balance=50000
 for r in s['ledger']:
  assert r['spent']==sum(t['amount'] for t in r['tickets']) and r['spent']<=1000;assert r['paid']==sum(t['paid'] for t in r['tickets']);balance+=r['paid']-r['spent'];assert r['bankrollAfter']==balance
  if r['spent']:
   assert all(t['amount']>=100 and t['amount']%100==0 for t in r['tickets']);assert r['expectedReturnPercent']>100
  if r['family'] in ['wide-box','quinella-box']:
   nums={n for t in r['tickets'] for n in t['numbers']};assert len(r['tickets'])==len(nums)*(len(nums)-1)//2;assert len({t['amount'] for t in r['tickets']})==1
  if r['family']=='two-axis':assert all(t['type']=='trio' and {a['num'] for a in r['anchors']}<=set(t['numbers']) for t in r['tickets'])
  if s['phase']=='chronological':assert r['trainThrough']<r['date']
text='''# 軸・軸なしBOXを取り入れた買い方比較

## 今回の実装

予想アシストの推定配当試験表示へ買い方選択を追加した。従来の自由構成を残し、「1頭軸・単複・BOXを比較」「2頭軸三連複も比較」を切替可能。最上位の試算案を1セット、別の買い方の代替案を最大2セットだけ表示し、代替は追加購入ではなくいずれか1案。全組合せを一覧で買わせない。

軸にはスコア・勝率・3着内率を表示。各買い目に仮定配当、推定的中率、個別の採算必要倍率、その倍率より高い場合の推定回収率例を付ける。外部の想定単勝オッズ取り込みや実オッズ取得は今回行わない。既存のスコア・印・確率/配当モデル・学習カタログ・DBを変更せず、買い方を束ねる処理だけを追加。

初期値の自由構成・低め配当は維持。軸やBOXが優れていると実証できたための採用ではなく、結果を確認するための試験表示。前回と同じ配当モデルなので、その誤差は残る。

## 買い方と選び方

- 軸候補：スコア上位2頭。同点の馬を馬番順などで軸に確定しない。勝率・好走率は既にスコアから推定されているため、同じスコアを二重加点しない。
- 相手/BOX候補：スコア上位5頭と境界の同点。同点を含め7頭以上なら候補切りを恣意的に行わずこの比較を保留。この候補範囲は固定した試験設定で、利益最大化で学習済みの条件ではない。
- 単複中心：軸候補の単勝、複勝、単勝＋複勝。
- 1頭軸：ワイド/馬連へ相手1〜3頭。軸単勝または複勝を加えた混合セットも比較。
- 軸なしBOX：3頭/4頭のワイド、馬連。必ず全3点/6点を同額購入。一部だけを消してBOXと呼ばない。
- 2頭軸：三連複の2頭軸流し、相手2〜3頭。2頭とも3着以内が必要なため別の集中リスクを持つ。通常の単複/ワイド/馬連の比較と分離する。

全馬PLの同じ上位3着シナリオを使い、同時的中/排他を保持。各買い方を全点同額の1セットとして1次元の共同ケリーを解き、1/4へ縮小し、1点100円単位へ切捨てる。全点100円以上を満たさないセットは買わない。上限1,000円、余りを使い切らず、少額を100円へ底上げしない。BOXで600円しか配分されなければ残400円を別券種へ勝手に足さない。

セット全体の推定回収率が100%超で、1/4ケリー後の期待対数資産増分が大きい案を選ぶ。単なる配当順・的中率順ではない。ただしセット全体が正でも一部の個別買い目が採算未達の場合があるため、その件数と個別必要倍率を表示する。すべての個別券が期待値正とは主張しない。

## 精算条件と対象

既存研究の不変study-inputを再利用。標準255R＝現行103R＋旧152R、同一データ学習試算と日付順診断を分離。日付順は現行62R/4日、旧112R/8日で、確率・配当モデルは対象日より前のレースだけで学習したものを再利用。スコア自体は発走前保存が未認証で、前向き運用実績ではない。今回の買い方も過去研究を見て考案した仮説なので、完全な未使用テストとはしない。

全条件は参照資金5万円固定、1/4ケリー、上限1,000円。同日の資金更新順の違いを混ぜない。精算残高には実払戻を反映するが、購入額計算の参照資金は毎回5万円で統一する。前回の逐次残高更新版43.6%ではなく、画面設定と同じ固定版42.1%を自由構成の比較基準とする。

推定配当で買い方を選び、精算は確定実配当のみ。的中組合せから逆算して購入対象を選ばない。未取得配当をハズレとみなさず、5券種の保存確認済みだけ使用。配当の仮定は低め、中心×90%、中心100%を比較。

## 現行・日付順62R、中心100%

|買い方|購入R|的中R|平均点数|購入額|実払戻|回収率|
|---|---:|---:|---:|---:|---:|---:|
'''
def table(s):
 roi=100*s['paid']/s['spent'] if s['spent'] else None
 return f"|{families[s['policy']]}|{s['purchaseRaces']}|{s['hitRaces']}|{s['meanTickets']:.2f}|{s['spent']:,}円|{s['paid']:,}円|{roi:.1f}%|\n" if roi is not None else f"|{families[s['policy']]}|0|0|—|0円|0円|購入なし|\n"
for s in runs:
 if s['engine']==engine and s['phase']=='chronological' and s['arm']=='central-100':text+=table(s)
text+='''
1頭軸は自由構成より数字が上がったが9R・的中2Rに依存し100%未満。軸なしBOXは購入できる機会が少なく、0/4や0/1で良否を断定しない。2頭軸三連複も0/3で根拠不足。自動選択は単複/1頭軸を中心に選んだが利益化していない。候補を読みやすく整理できることと、予測精度や期待値が改善することは別。

## 現行・日付順62R、中心×90%

|買い方|購入R|的中R|平均点数|購入額|実払戻|回収率|
|---|---:|---:|---:|---:|---:|---:|
'''
for s in runs:
 if s['engine']==engine and s['phase']=='chronological' and s['arm']=='central-90':text+=table(s)
text+='''
低めシナリオは全方式で購入0。購入を出すために初期の配当仮定を緩めていない。同一データ103R試算、旧方式、各買い方・3仮定の全96条件は[summary](summary.json)、[全購入・精算明細](settlement-ledger.json.gz)。資金の最大下落額も保存。単一の好成績を拾って最適ルールと称さない。

## 表示上の扱いと次の確認

ボックス/流しの名称通りの全点と金額が出ること、軸の信頼指標、実オッズとの比較目安を確認できる。一方、少数の的中や配当モデルの過大推定に左右されており、次の新規開催で候補と結果を蓄積して確認する必要がある。軸率の固定下限や対象頭数を、この同じ結果で勝てるように後から調整していない。

推定配当は的中した場合の条件付き平均であり、実市場オッズではない。ケリー計算も仮定価格がつく前提の試算。実際の価格が変われば期待値や配分を再検討する。別案は合算しない。週次の既存確率/配当カタログ更新をそのまま利用し、今回の候補範囲を自動最適化する新しい予約は追加しない。

DB接続・読み書き0。コードは `ticket-structure-model.js`、関連単体試験とブラウザーの切替/スマホ幅検証を実施。公開確認はpublic-verification.json。再現はrun.cjs→report.py。
''';(P/'README.md').write_text(text)
source=R/'maintenance/prediction-research/20261229-relaxed-payout-trials/study-input.json.gz';(P/'source-provenance.json').write_text(json.dumps({'source':str(source.relative_to(R)),'sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'gitHeadBeforeCommit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip(),'sameSavedSourceReused':True,'httpFetchesForResearch':0,'dbReads':0,'dbWrites':0},indent=2)+'\n')
(P/'validation.json').write_text(json.dumps({'comparisons':len(runs),'boxAllPairsEqualStakesVerified':True,'axisMembershipVerified':True,'budgetAndActualSettlementVerified':True,'chronologicalDatesVerified':True,'defaultStyleUnchanged':'free','defaultScenarioUnchanged':'low','dbReads':0,'dbWrites':0,'externalOddsImported':False,'profitValidated':False},indent=2)+'\n')
(P/'artifact-hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(P.iterdir()) if p.is_file() and p.name not in ['artifact-hashes.json','public-verification.json']},indent=2)+'\n')
print('validated',len(runs))
