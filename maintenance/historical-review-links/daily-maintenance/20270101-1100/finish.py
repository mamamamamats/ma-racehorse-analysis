from pathlib import Path
import json,gzip,hashlib
P=Path(__file__).resolve().parent;R=P.parents[3];dump=lambda n,v:(P/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n');assert not json.loads((P/'notion-export.json').read_text())['candidatesToRegister'];assert not json.loads((P/'grade-candidates.json').read_text())['candidates']
for r in json.loads((P/'requests.json').read_text()):assert hashlib.sha256(gzip.decompress((P/r['file']).read_bytes())).hexdigest()==r['sha256']
for r in json.loads((P/'result-checks.json').read_text()):assert hashlib.sha256(gzip.decompress((R/r['resultFile']).read_bytes())).hexdigest()==r['rawSha256']
for r in json.loads((P/'cached-history-provenance.json').read_text()):assert hashlib.sha256((R/r['file']).read_bytes()).hexdigest()==r['sha256']
assert hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest()==json.loads((P/'source-input.json').read_text())['zipSha256'];master=json.loads((R/'.local/day-preparation-20270101-1100/master.json').read_text());by={h['name']:h for h in master['horses']};l=json.loads((P.parent/'latest.json').read_text());carried=[]
for f in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/f).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);carried.append({'id':c['id'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(carried)==30;dump('carried-candidates-recheck.json',carried);logs=json.loads((P/'grade-screening-log.json').read_text())
for x in logs:
 assert by[x['horseName']]['races'][x['sourceIndex']]==x['original']
 if x['decision']=='prior-decision-preserved' or x['original']['eval']=='F':continue
 if x['horseName']=='コニーアイランド':x['reason']='既承認Aと、外を回すロス/上位は内を走った白菊賞Aを保持。展開恩恵も差し切った勝利B、スローで後方のCは併記された留保を確認し据置。'
 elif x['horseName']=='サンセリテ':x['reason']='終始外のロスを伴い勝ち馬の失速しないラップ中で伸びた新馬A、スムーズで伸び負けのDを確認し据置。'
 else:x['reason']='上位への切れ負け/着差のあるDを維持。新馬の進路狭い可能性は断定できないため一律に評価を上げない。'
dump('grade-screening-log.json',logs);s=json.loads((P/'summary.json').read_text());s.update(officialReviewCasesChecked=2,notionNewRows=0,originalChangedGradeHolds=sum(c['originalMatches']!=1 for c in carried));dump('summary.json',s);dump('validation.json',{'rawHashesMatch':True,'reusedResultHashesMatch':True,'zipUnchanged':True,'originalsAndOrderPreserved':True,'notionNewRows':0,'dbReads':0,'dbWrites':0})
(P/'README.md').write_text("""# 2027/1/1 11時：3頭21走・新規評価候補なし

最新main 89e3598、AGENTS.mdなし、CONTINUE/README/batches/backlog/remaining/pause、最新評価承認/Notion記録、12/20取得方針と09時引継ぎを確認。他タスク変更、既存不変バッチ・承認履歴を保持。Firestore接続・読取・書込0件。公開索引・ZIP・アプリ・採点式・保存予想不変。

公開出馬表に12/28以降の直近予定なし。次の未取得キューからエーデルハイ、コニーアイランド、サンセリテへ進んだ。メトロポリターナ除外。

## 評価見直し候補一覧

新規候補0件。全9回顧を点検し、承認待ち30件を維持。[本日09時の引継ぎ](../20270101-0900/README.md)／[最新候補の原文一覧](../20261231-1500/README.md)／[Notion承認台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)。

|候補ID|馬名|対象レース|現在評価|提案評価|回顧原文|理由|確信度|
|---|---|---|---|---|---|---|---|

コニーアイランド白菊賞A（RG-20c6c492d201）は既承認を尊重し再提案しない。新馬Aは出遅れ/スロー後方から早めに仕掛けて差し切り、サンセリテAは終始外のロスを伴い末脚を使った点を評価して据置。エーデルハイDは着差・切れ負けと不利可能性の留保を確認し、断定できない進路不利のみで引上げない。未勝利勝ちのみを理由に下げず、Fは能力評価困難として扱う。[点検ログ](grade-screening-log.json)・[過去判断](prior-decisions.json)。

exportスクリプトで未登録0件を確認、Notion新規作成・承認/保存/反映結果の上書きなし。既存原本変化は再照合待ちを保持。[既存候補再点検](carried-candidates-recheck.json)。

## 取得・照合・準備

- 通常HTTP4GET全200、馬別履歴3頭21走＋結果1ページ取得。2照合は保存済み同一新馬結果を再利用。拒否・再試行・UA偽装・プロキシ切替なし。[原応答gzip・URL・時刻・SHA256](requests.json)。取得済み馬の再取得なし。
- 馬名・生年月日、新馬までの掲載範囲、全列/空セル、集計8/6/7出走・着別内訳一致。可視ページ送り・取消除外・中止・非レース行なし。掲載中央履歴の確認であり地方海外を含む生涯完全性/JRA公式とは主張しない。[範囲検証](coverage-check.json)。
- 新馬結果3照合で正式名・日付・場・芝ダート距離・本人着順・アプリ本人馬番一致。エーデルハイ8着、サンセリテ2着は同じ中山2025/9/13新馬を再利用、コニーアイランドは中京2025/8/2新馬1着を確認。本文の年/本人着順不足を配列順や消去法だけで補完しない。[結果照合](result-checks.json)。
- 保存公式1頭2回顧は全て `official-history-not-current`、確定0。[計画](matching-plan.json)・[元根拠](cached-history-provenance.json)。他2頭の公式履歴は保存バッチになく、第三者資料を公式履歴として作り上げない。JRA定期疎通なし。
- 新規適用準備0件。未紐付け6記録を第三者領域へ追加し累計537件保留。個別の正式名・年・本人着順・同名複数等の未解消と公式専用適用手順の未対応が残るため、適用準備完了と数えない。[作業候補](staged-unlinked-reviews.json)。

## 16:30共通引継ぎ・再開位置

保存累計25,630、旧未適用5件/2頭維持。次の不変batch-108、本回追加なし。停止フラグ不変・日中DB0。第三者537件を公式専用runnerへ投入しない。評価保存は別のNotion明示承認タスク。

次は[next-horses](next-horses.json)残り22頭から。今回3頭は資料再利用し再取得しない。メトロポリターナ除外。403/429の回は同一サイト追加取得・リトライ停止。

検証：原応答/保存資料ハッシュ一致、ZIP不変、本文/評価/紐付け/配列位置不変、候補重複作成なし。DB読み書き0件。
""")
