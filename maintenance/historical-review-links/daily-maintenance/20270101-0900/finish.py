from pathlib import Path
import json,gzip,hashlib
P=Path(__file__).resolve().parent;R=P.parents[3];dump=lambda n,v:(P/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n');assert not json.loads((P/'notion-export.json').read_text())['candidatesToRegister'];assert not json.loads((P/'grade-candidates.json').read_text())['candidates']
for r in json.loads((P/'requests.json').read_text()):assert hashlib.sha256(gzip.decompress((P/r['file']).read_bytes())).hexdigest()==r['sha256']
for r in json.loads((P/'result-checks.json').read_text()):assert hashlib.sha256(gzip.decompress((R/r['resultFile']).read_bytes())).hexdigest()==r['rawSha256']
for r in json.loads((P/'cached-history-provenance.json').read_text()):assert hashlib.sha256((R/r['file']).read_bytes()).hexdigest()==r['sha256']
assert hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest()==json.loads((P/'source-input.json').read_text())['zipSha256'];master=json.loads((R/'.local/day-preparation-20270101-0900/master.json').read_text());by={h['name']:h for h in master['horses']};l=json.loads((P.parent/'latest.json').read_text());carried=[]
for f in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/f).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);carried.append({'id':c['id'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(carried)==30;dump('carried-candidates-recheck.json',carried);logs=json.loads((P/'grade-screening-log.json').read_text())
for x in logs:
 assert by[x['horseName']]['races'][x['sourceIndex']]==x['original']
 if x['decision']=='prior-decision-preserved' or x['original']['eval']=='F':continue
 if x['horseName']=='エイズルブルーム':x['reason']='位置取り不利/足は使えたB、スムーズでも上位に及ばないC、距離/スタート留保のDを点検し据置。既存S保留と度外視のFは別判断として保持。'
 else:x['reason']='後方まま/直線時点の位置と、スロー先行で伸び負けの短文を点検。追加根拠なしで評価を断定変更せず据置。'
dump('grade-screening-log.json',logs);s=json.loads((P/'summary.json').read_text());s.update(officialReviewCasesChecked=2,notionNewRows=0,originalChangedGradeHolds=sum(c['originalMatches']!=1 for c in carried));dump('summary.json',s);dump('validation.json',{'rawHashesMatch':True,'reusedResultHashesMatch':True,'zipUnchanged':True,'originalsAndOrderPreserved':True,'notionNewRows':0,'dbReads':0,'dbWrites':0})
(P/'README.md').write_text("""# 2027/1/1 09時：3頭17走・新規評価候補なし

最新main 1c9ee13、AGENTS.mdなし、CONTINUE/README/batches/backlog/remaining/pause、最新評価/Notion承認記録、12/20取得方針・12/31引継ぎを確認。他タスク変更・既存不変バッチ・承認履歴を保持。Firestore接続・読取・書込0件。公開索引・ZIP・アプリ・採点式・保存予想は変更なし。

公開出馬表に12/28以降の直近予定なし。次の未取得キューからイソダ、イッツユー、エイズルブルームへ進んだ。メトロポリターナ除外。

## 評価見直し候補一覧

今回の新規候補0件。13回顧を点検し既存判断を維持。承認待ち30件。[前日15時の原文一覧](../20261231-1500/README.md)／[11時](../20261231-1100/README.md)／[09時](../20261231-0900/README.md)／[Notion承認台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)。

|候補ID|馬名|対象レース|現在評価|提案評価|回顧原文|理由|確信度|
|---|---|---|---|---|---|---|---|

エイズルブルーム未勝利S（RG-6857e5fb90f0）は過去保留を保持し再提案しない。位置取りと末脚を示すB、スムーズでも上位に及ばないC、スタート/距離留保のDを点検し据置。Fは能力評価困難として保持。未勝利勝ちのみを理由とする降格なし。[全点検ログ](grade-screening-log.json)・[過去判断](prior-decisions.json)。

既存exportスクリプトで未登録0件を確認。Notion行の承認/保存/反映結果は変更なし。既存原本変化は再照合待ちを保持。[再点検](carried-candidates-recheck.json)。

## 取得・照合・準備

- 通常HTTP4GET全200、馬別履歴3頭17走＋結果1ページ取得。2照合は保存済み同じ新馬結果を再利用。拒否・リトライ・UA偽装・プロキシ切替なし。[原応答gzip・URL・時刻・SHA256](requests.json)。取得済み馬の再取得なし。
- 馬名/生年月日、新馬までの掲載範囲、全列/空セル、集計5/2/10出走・着別内訳一致。可視ページ送り・取消除外・中止・非レース行なし。掲載中央履歴の確認であり地方海外を含む生涯完全性/JRA公式とは主張しない。[範囲検証](coverage-check.json)。
- 結果3照合の正式名・日付・場・芝ダート距離・本人着順・アプリ本人馬番一致。エイズルブルームは2025/10/25京都芝1600新馬3着を確認。本人着順や明示年を欠く別回顧を配列順/消去法から確定しない。[結果照合](result-checks.json)。
- 保存公式1頭2回顧は全て `official-history-not-current`、確定0。[計画](matching-plan.json)・[元根拠](cached-history-provenance.json)。他2頭の公式履歴は保存バッチになく、第三者を公式資料として偽装しない。JRA定期疎通なし。
- 新規適用準備0件。未紐付け6記録を第三者領域へ追加し累計531件保留。本文/年/本人着順/同名複数等の個別未解消と公式専用適用手順への未対応があり、適用準備完了と数えない。[作業候補](staged-unlinked-reviews.json)。

## 16:30共通引継ぎ・再開位置

保存累計25,630、旧未適用5件/2頭保持。次の不変batch-108、本回追加なし。停止フラグ不変・日中DB0。第三者531件を公式専用runnerへ投入しない。評価保存は別のNotion明示承認タスク。

次は[next-horses](next-horses.json)残り25頭から。今回3頭は再取得せず資料再利用。メトロポリターナ除外。403/429の回は同一サイト追加取得・再試行停止。

検証：原応答/再利用資料のハッシュ一致、ZIP不変、本文/評価/紐付け/配列位置不変、候補の重複追加なし。DB読書0件。
""")
