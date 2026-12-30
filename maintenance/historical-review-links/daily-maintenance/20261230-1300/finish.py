from pathlib import Path
import json,gzip,hashlib
P=Path(__file__).resolve().parent;R=P.parents[3];dump=lambda n,v:(P/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n');s=json.loads((P/'summary.json').read_text());e=json.loads((P/'notion-export.json').read_text());assert not e['candidatesToRegister'];assert not json.loads((P/'grade-candidates.json').read_text())['candidates'];coverage=json.loads((P/'coverage-check.json').read_text());s.update(fetchedActualStarts=sum(x['aggregateStarts'] for x in coverage),didNotFinishRows=sum(x['didNotFinishRows'] for x in coverage),officialReviewCasesChecked=3,notionNewRows=0);dump('summary.json',s)
for r in json.loads((P/'requests.json').read_text()):assert hashlib.sha256(gzip.decompress((P/r['file']).read_bytes())).hexdigest()==r['sha256']
for r in json.loads((P/'result-checks.json').read_text()):assert hashlib.sha256(gzip.decompress((R/r['resultFile']).read_bytes())).hexdigest()==r['rawSha256']
for r in json.loads((P/'cached-history-provenance.json').read_text()):assert hashlib.sha256((R/r['file']).read_bytes()).hexdigest()==r['sha256']
assert hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest()==json.loads((P/'source-input.json').read_text())['zipSha256']
master=json.loads((R/'.local/day-preparation-20261230-1300/master.json').read_text());by={h['name']:h for h in master['horses']};l=json.loads((P.parent/'latest.json').read_text());carried=[]
for f in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/f).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);carried.append({'id':c['id'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(carried)==25;dump('carried-candidates-recheck.json',carried)
logs=json.loads((P/'grade-screening-log.json').read_text())
for x in logs:
 if x['decision']=='prior-decision-preserved' or x['original']['eval']=='F':continue
 n=x['horseName'];i=x['sourceIndex']
 if n=='マリンディーゼル':x['reason']='Dの先行伸び負け/ジリ足は維持。中団から伸びずのCは短文で降格を断定せず据置。'
 elif n=='リトルエンジェル':x['reason']='後方まま/ジリ足のDを維持。位置取りだけで好走根拠を補完しない。'
 elif n=='モーニングマジック':x['reason']='上位との差、スムーズさ、追出し遅れ、末脚の記載を確認。Aは僅差/外ロス/追出し遅れ等の評価余地あり、C/Dは伸び負けの留保を反映して据置。'
 assert by[n]['races'][i]==x['original']
dump('grade-screening-log.json',logs)
dump('validation.json',{'rawHashesMatch':True,'reusedResultHashesMatch':True,'zipUnchanged':True,'originalsAndOrderPreserved':True,'newNotionCandidates':0,'dbReads':0,'dbWrites':0})
(P/'README.md').write_text('''# 2026/12/30 13時：3頭25走取得・新規評価候補なし

最新main 76bd1d4、AGENTS.mdなし、CONTINUE/README/batches/backlog/remaining/pause、最新評価/Notion承認記録、12/20取得方針と11時引継ぎを確認。別タスクの変更、既存不変バッチと承認履歴を保持。公開索引・ZIP・アプリ・採点式・保存予想は変更なし。Firestore接続・読み書き0件。

直近予定の公開出馬表は12/28以降なし。次の未取得キューからマリンディーゼル、モーニングマジック、リトルエンジェルへ進んだ。メトロポリターナ除外。

## 評価見直し候補一覧

**今回の新規候補は0件**。全25回顧を点検し、変更を断定する追加案を出さなかった。承認待ち25件は維持。[本日09時の原文一覧](../20261230-0900/README.md)／[11時の原文一覧](../20261230-1100/README.md)／[Notion台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)。

|候補ID|馬名|対象レース|現在評価|提案評価|回顧原文|理由|確信度|
|---|---|---|---|---|---|---|---|

モーニングマジックのS（RG-9eda7b6a39d7）は過去保留、AのRG-1f37bd7f6e42/RG-f47cd34e707cは既承認を尊重し再提案しない。その他Aにも僅差・外ロス・追出し遅れ等の評価余地があり据置。Fは能力評価困難として保持し、桂川Sの休み明け/適性の留保やマリンディーゼル競走中止をDへ置換しない。未勝利勝ちだけを理由とする降格なし。[全点検ログ](grade-screening-log.json)・[過去判断](prior-decisions.json)。

既存exportスクリプトで未登録0件を確認し、Notionへの新規作成・承認/保存状態の変更なし。既存原本変化2件は再照合待ちのまま。[再点検](carried-candidates-recheck.json)。

## 取得・照合・準備

- 通常HTTP4GET全200。馬別履歴3頭25走、結果1ページ取得、2照合は保存済み同一結果ページを再利用。拒否・リトライ・UA偽装・プロキシ切替なし。[原応答gzip・URL・時刻・SHA256](requests.json)。取得済み馬の再取得なし。
- 馬名・生年月日・新馬までの掲載範囲、全列/空セル、集計出走数4/17/4・着別内訳を確認。マリンディーゼルの中止1走は出走として計上されており、通常着順・取消/除外・非レース行と区別。可視ページ送り・取消除外・転出入等の非レース行なし。掲載中央履歴の範囲であり、地方海外を含む生涯完全性や公式資料とは主張しない。[範囲検証](coverage-check.json)。
- 結果3照合で正式名・日付・場・芝ダート距離・本人着順・アプリ本人馬番が一致。モーニングマジックの結果正式名は「サラ系4歳上1000万円以下」であり、アプリ「4歳以上2勝クラス」と表記が異なる。略称一致だけで確定せず、同条件複数出走・本文の年/本人着順等の個別条件を保留。[照合](result-checks.json)。
- 保存公式1頭3回顧の既存matcher再照合は全て `official-history-not-current`、確定0。[計画](matching-plan.json)・[保存元](cached-history-provenance.json)。他2頭の公式履歴はバッチに見つからず、第三者資料から公式履歴を捏造しない。JRA定期疎通なし。
- **新規適用準備0件**。未紐付け12記録を第三者作業領域へ追加し累計486件保留。正式名・年・本文/本人着順・同名複数出走等の未解消と公式専用適用手順の未対応が残るため、適用準備完了と数えない。[作業候補](staged-unlinked-reviews.json)。

## 16:30共通引継ぎ・再開位置

保存累計25,630、旧未適用5件/2頭を維持。次のbatch-108、本回の追加なし。停止フラグは変更せず日中DB0。第三者486件を公式専用runnerへ投入しない。評価は別のNotion明示承認タスクでのみ保存。

次は[next-horses](next-horses.json)残り41頭から。今回取得した3頭は再取得せず再利用。メトロポリターナ除外。403/429が出た回は同一サイト追加取得・再試行停止。

検証：原応答/再利用資料のSHA256一致、公開ZIP不変、元本文/評価/紐付け/配列位置不変、既登録候補の重複作成なし。DB読書0件。
''')
