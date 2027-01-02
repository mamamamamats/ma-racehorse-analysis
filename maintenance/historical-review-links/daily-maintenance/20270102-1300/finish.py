from pathlib import Path
import json,gzip,hashlib
P=Path(__file__).resolve().parent;R=P.parents[3];dump=lambda n,v:(P/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n');assert not json.loads((P/'notion-export.json').read_text())['candidatesToRegister'];assert not json.loads((P/'grade-candidates.json').read_text())['candidates']
for r in json.loads((P/'requests.json').read_text()):assert hashlib.sha256(gzip.decompress((P/r['file']).read_bytes())).hexdigest()==r['sha256']
for r in json.loads((P/'result-checks.json').read_text()):assert hashlib.sha256(gzip.decompress((R/r['resultFile']).read_bytes())).hexdigest()==r['rawSha256']
for r in json.loads((P/'cached-history-provenance.json').read_text()):assert hashlib.sha256((R/r['file']).read_bytes()).hexdigest()==r['sha256']
assert hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest()==json.loads((P/'source-input.json').read_text())['zipSha256'];master=json.loads((R/'.local/day-preparation-20270102-1300/master.json').read_text());by={h['name']:h for h in master['horses']};l=json.loads((P.parent/'latest.json').read_text());carried=[]
for f in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/f).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);carried.append({'id':c['id'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(carried)==24;dump('carried-candidates-recheck.json',carried);logs=json.loads((P/'grade-screening-log.json').read_text())
for x in logs:
 assert by[x['horseName']]['races'][x['sourceIndex']]==x['original']
 if x['decision']=='prior-decision-preserved' or x['original']['eval']=='F':continue
 if x['horseName']=='リリードリーマー':x['reason']='外ロス/展開不向きC、スムーズな前有利で伸び負けD、進路切替えながら末脚を使った既承認Aを点検。失速Cのメンタル留保や原本変化した既存候補は保持し新規断定変更なし。'
 else:x['reason']='後方まま/位置悪くジリ足のDと、終始外を回しながら勝った既存S保留を保持。短文から新しい変更を断定しない。'
dump('grade-screening-log.json',logs);s=json.loads((P/'summary.json').read_text());s.update(officialReviewCasesChecked=2,notionNewRows=0,originalChangedGradeHolds=sum(c['originalMatches']!=1 for c in carried));dump('summary.json',s);dump('validation.json',{'rawHashesMatch':True,'reusedResultHashesMatch':True,'zipUnchanged':True,'originalsAndOrderPreserved':True,'notionNewRows':0,'dbReads':0,'dbWrites':0})
(P/'README.md').write_text("""# 2027/1/2 13時：3頭20走・新規評価候補なし

最新main d52d20d、AGENTS.mdなし、CONTINUE/README/batches/backlog/remaining/pause、最新承認・Notion記録、12/20取得方針と11時引継ぎを確認。既保存31件を再提案しない。他タスク変更・既存不変バッチ・承認履歴を保持。本回Firestore接続・読取・書込0件。公開索引・ZIP・アプリ・採点式・保存予想不変。

公開出馬表に12/28以降の直近予定なし。次の未取得キューからリリードリーマー、レイクストライプス、レイナロハルンバへ進んだ。メトロポリターナ除外。

## 評価見直し候補一覧

新規候補0件。全12回顧を点検し未保存24件を維持。[本日09時原文一覧](../20270102-0900/README.md)／[11時原文一覧](../20270102-1100/README.md)／[Notion台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)。

|候補ID|馬名|対象レース|現在評価|提案評価|回顧原文|理由|確信度|
|---|---|---|---|---|---|---|---|

リリードリーマーの未勝利A（RG-2617e8ccc329）は既承認を保持。新馬の既存候補RG-e9afeb8e08fdは手動紐付け等に伴う原本変化の再確認待ちを保持。レイクストライプス新馬S（RG-97bc9f576ae6）は過去保留を尊重して再提案しない。その他は不利/展開恩恵/末脚・失速とメンタル等の留保を確認し据置。未勝利勝ちのみを理由に下げず、Fは能力評価困難として扱う。[点検ログ](grade-screening-log.json)・[過去判断](prior-decisions.json)。

exportスクリプトで未登録0件を確認。Notionの新規作成・承認/保存/反映結果の上書きなし。編集8件・原本変化等の保留を維持。[既存候補再点検](carried-candidates-recheck.json)。

## 取得・照合・準備

- 通常HTTP3GET全200、馬別履歴3頭20走取得。結果3照合は全て保存済み3ページを再利用し新規結果取得0。拒否・リトライ・UA偽装・プロキシ切替なし。[原応答gzip・URL・時刻・SHA256](requests.json)。取得済み馬の再取得なし。
- 馬名/生年月日、新馬までの掲載範囲、全列/空セル、集計13/2/5出走・着別内訳一致。可視ページ送り・取消除外・中止・非レース行なし。掲載中央履歴の確認であり地方海外を含む生涯完全性/JRA公式とは主張しない。[範囲検証](coverage-check.json)。
- 新馬結果3照合で正式名・日付・場・芝ダート距離・本人着順・アプリ本人馬番一致。リリードリーマー2024/6/22東京芝1400稍重8着、レイクストライプス2024/11/17東京ダ1600良1着、レイナロハルンバ2025/9/13中山芝1600稍重13着を確認。年/本人着順を欠く回顧を配列順や消去法から確定しない。[結果照合](result-checks.json)。
- 保存公式1頭2回顧を既存matcherで再照合、同名複数1・本人着順不足1、確定0。[計画](matching-plan.json)・[元根拠](cached-history-provenance.json)。他2頭の公式履歴は保存バッチになく、第三者から公式履歴を作り上げない。JRA定期疎通なし。
- 新規適用準備0件。未紐付け6記録を第三者領域へ追加、累計567件保留。正式名/年/本人着順/同名複数等の未解消と公式専用適用手順の未対応があり適用準備完了と数えない。[作業候補](staged-unlinked-reviews.json)。

## 16:30共通引継ぎ・再開位置

保存累計25,630、旧未適用5件/2頭維持。次の不変batch-108、本回追加なし。停止フラグ不変・日中DB0。第三者567件を公式専用runnerへ投入しない。評価保存は別のNotion明示承認タスク、既保存31件は再適用しない。

次は[next-horses](next-horses.json)残り7頭から。今回3頭は保存資料を再利用し再取得しない。メトロポリターナ除外。403/429の回は同一サイト追加取得・リトライ停止。

容量節約のため、展開済みの一時マスターが最新ZIPの全内容と一致することを確認して参照再利用。既存マスター/成果/原応答を削除せず複製を作らない。

検証：原応答/保存資料ハッシュ一致、ZIP不変、本文/評価/紐付け/配列位置不変、候補重複追加なし。DB読み書き0件。
""")
