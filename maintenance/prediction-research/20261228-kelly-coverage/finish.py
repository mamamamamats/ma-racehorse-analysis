from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parent
runs=json.loads((P/'kelly-comparison.json').read_text());coverage=json.loads((P/'coverage.json').read_text());baseline=json.loads((P/'fixed-ticket-comparators.json').read_text())
for run in runs:
 balance=50000
 for r in run['ledger']:
  assert r['bankrollBefore']==balance
  assert r['spent']<=1000 and all(t['stake']%100==0 and t['stake']>=0 for t in r['tickets'])
  balance+=r['paid']-r['spent'];assert abs(balance-r['bankrollAfter'])<1e-6
 assert abs(balance-run['finalBankroll'])<1e-6
text='''# 全件の配当・オッズ収録確認と分数ケリー比較

## 対象と区別

公開manifestの現行参照ファイルを全件走査。予想414文書・結果576文書・馬マスターを確認し、オッズ名のフィールドは0。確定配当は各券種451レースにあり、標準予想・出馬表・本人着順を照合し重複排除した255レース（旧152・現行103）で利用できた。全コレクションの走査件数とSHA256は coverage.json / source-provenance.json。

配当があることと全馬の単勝オッズがあることは異なる。勝った馬の配当だけから買い目を選ぶと結果漏洩になるので行わない。固定買い目の精算には確定配当だけで足りるが、期待値による選別には外れ馬券を含む価格が必要。

保存履歴オッズ55頭分のうち標準予想と厳密に一致した51頭分を全て使用。現行18頭・7レース、旧33頭。51頭は51レースではない。全馬のオッズが揃うレースは0。旧モデルへ現行モデルの係数を流用せず、旧152Rから別途200回再抽出して係数を学習した。同着で上位3着が一意でないレースは係数学習から除外される。旧と現行の成績は混合しない。

## ケリー比較

運用総資金50,000円、1レース上限1,000円、100円単位切り捨て。通常・1/2・1/4それぞれの資金残高を逐次更新した。購入集合は保存された単勝価格だけ。全出走馬を確率の分母に残し、同じレースの単勝同士が同時的中しない共同シナリオで期待対数資産を最適化した。上限内で最適化した通常ケリー額を分数倍するため、レース上限に達する場合は割合通りの単純比較にはならない。

日付順、同日はraceId順。発走時刻順未確認なので当日中の資金更新順は実運用の再現ではない。日次上限は未設定。平均EV>100%と、再学習の下側10%でもEV>100%の2方式を比較。90%は初期のリスク設定で、最適性が学習された値ではない。

**これは偏った過去の履歴価格と同じ結果を学習にも使った感度試算。購入可能時刻のオッズではなく、将来成績・利益・最適分数を実証していない。保存価格のない馬を買えないため、最適な全買い目集合の比較でもない。**

|モデル|選別|ケリー割合|購入R|購入額|払戻|回収率|終了資金|最大下落額|
|---|---|---:|---:|---:|---:|---:|---:|---:|
'''
for r in runs:
 text+=f"|{'現行' if r['engine'].endswith('v3') else '旧'}|{'平均EV' if r['gate']=='mean' else '下側EV'}|{r['fraction']:g}|{r['purchaseRaces']}|{r['spent']:,.0f}円|{r['paid']:,.0f}円|{r['roiPercent']:.1f}%|{r['finalBankroll']:,.0f}円|{r['maxDrawdownYen']:,.0f}円|\n" if r['roiPercent'] is not None else ''
text+='''
詳細: [配分・精算台帳](kelly-comparison.json)。最大下落額はこの並びの残高ピークからの差であり、将来の損失上限ではない。

## より広い確定配当の集計

先に固定した「スコア1位の単勝/複勝」「1・2位のワイド/馬連」を各100円で精算。境界同点は除外し、結果を見て馬を選ばない。これは期待値選別でもケリー配分でもない。

|モデル|券種|対象R|購入額|払戻|回収率|
|---|---|---:|---:|---:|---:|
'''
for r in baseline:text+=f"|{'現行' if r['engine'].endswith('v3') else '旧'}|{dict(win='単勝',place='複勝',wide='ワイド',quinella='馬連')[r['type']]}|{r['races']}|{r['spent']:,}円|{r['paid']:,}円|{r['roiPercent']:.1f}%|\n"
text+='''
[全精算明細](fixed-ticket-comparators.json)。保存スコアが発走前に確定していたことは未確認。後日生成・更新した予想を含む可能性があり、実時間成績とは呼ばない。

## 結論・再開

18件はアプリの結果件数ではなく、現行方式に一致する保存単勝価格の件数だった。全件確認しても配当から外れ馬のオッズは補えない。今回は旧方式の33頭分も別途試算できたが、1/4が最良と決める根拠には不足。現行の試算は払戻が同じ1頭の勝利に依存する。

次は全出走馬の同一時点オッズと取得時刻、発走前予想を残す必要がある。単勝・複勝・ワイド・馬連の混合配分には各候補の価格が必要。1/4は当面の仮設定に留め、週次の購入可能データで利益・下落額・対数資産成長を比較する。期待値だけでなく確率校正の確認も継続する。

再現: `python maintenance/prediction-research/20261228-kelly-coverage/run.py`、続いて `finish.py`。公開アプリ・採点式・予想・DBは変更せず、Firestore接続・読み書き0。運用残高50,000円は今回の試算条件で、アプリ設定へ自動保存していない。
'''
(P/'README.md').write_text(text)
(P/'validation.json').write_text(json.dumps({'riskTestsPassed':9,'settlementAndBudgetAssertions':True,'runs':len(runs),'dbReads':0,'dbWrites':0,'appChanged':False,'profitValidated':False},indent=2)+'\n')
(P/'artifact-hashes.json').write_text(json.dumps({str(p.name):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(P.iterdir()) if p.is_file() and p.name!='artifact-hashes.json'},indent=2)+'\n')
print(text)
