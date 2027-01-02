from pathlib import Path
import json,gzip,hashlib,datetime,subprocess
P=Path(__file__).resolve().parent;R=P.parents[3];dump=lambda n,v:(P/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n');N=R/'maintenance/review-grade-audit/notion-approvals';e=json.loads((P/'notion-export.json').read_text());created=json.loads(json.loads((P/'notion-create-response.json').read_text())['content'][0]['text'])['pages'];readback=json.loads(json.loads((P/'notion-readback.json').read_text())['content'][0]['text']);assert len(readback['results'])==1 and not readback['has_more'];cd=json.loads((N/'candidates.json').read_text());rd=json.loads((N/'rows.json').read_text());done={c['id'] for c in json.loads((N/'completed.json').read_text())['completed']}
for c in e['candidatesToRegister']:
 assert c['id'] not in done and c['id'] not in {x['id'] for x in cd['candidates']};page=next(p for p in created if p['properties']['候補ID']==c['id']);row=next(x for x in readback['results'] if x['候補ID']==c['id']);assert row['承認してDB更新']=='__NO__';assert all(row[k]==v for k,v in page['properties'].items());cd['candidates'].append(c);rd['pages'].append(page)
(N/'candidates.json').write_text(json.dumps(cd,ensure_ascii=False,indent=2)+'\n');(N/'rows.json').write_text(json.dumps(rd,ensure_ascii=False,indent=2)+'\n')
for req in json.loads((P/'requests.json').read_text()):
 if req.get('file'):assert hashlib.sha256(gzip.decompress((P/req['file']).read_bytes())).hexdigest()==req['sha256']
for c in json.loads((P/'result-checks.json').read_text()):assert hashlib.sha256(gzip.decompress((R/c['resultFile']).read_bytes())).hexdigest()==c['rawSha256']
assert hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest()==json.loads((P/'source-input.json').read_text())['zipSha256']
hs=json.loads(gzip.decompress((P/'app-review-input.json.gz').read_bytes()));s=json.loads((P/'summary.json').read_text());cs=json.loads((P/'grade-candidates.json').read_text())['candidates'];assert all(next(h for h in hs if h['name']==c['horseName'])['races'][c['sourceIndex']]==c['original'] for c in cs)
# Preserve all pending originals and report public source conflicts without overwriting.
master=json.loads((R/'.local/day-preparation-20270102-0900/master.json').read_text());by={h['name']:h for h in master['horses']};lfile=P.parent/'latest.json';l=json.loads(lfile.read_text());carried=[]
for file in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/file).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);carried.append({'id':c['id'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(carried)==23;dump('carried-candidates-recheck.json',carried);s['notionSynced']=True;s['officialReviewCasesChecked']=3;s['originalChangedGradeHolds']=sum(c['originalMatches']!=1 for c in carried);dump('summary.json',s)
esc=lambda x:str(x).replace('&','&amp;').replace('|','&#124;').replace('\r','').replace('\n','<br>')
text="""# 2027/1/2 09時：3頭36走・評価1候補

最新main d97266b、AGENTS.mdなし、CONTINUE/README/batches/backlog/remaining/pause、最新評価/Notion承認記録・run-0yoXCi保存10件/台帳累計31件、12/20取得方針と前日引継ぎを確認。他タスク変更・既存不変バッチ・承認履歴を保持。本回Firestore接続・読取・書込0件。公開索引・ZIP・アプリ・採点式・保存予想不変。

公開出馬表に12/28以降の直近予定なし。次の未取得キューからヒルノハンブルク、ビッグチャン、ベイビーベリッシモへ進んだ。メトロポリターナ除外。

## 新規評価見直し候補（承認待ち）

|候補ID|馬名|対象レース・コース|現在評価|提案評価|回顧原文|理由|確信度|
|---|---|---|---|---|---|---|---|
"""
for c in cs:text+='|'+'|'.join(map(esc,[c['id'],c['horseName'],c['original']['name']+' '+c['original'].get('track',''),c['original']['eval'],c['proposedGrade'],c['original']['comment'],c['reason'],c['confidence']]))+'|\n'
text+="""
[Notion台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)の既存ID重複なしを照合し1件を未チェック追加。原文全文・現在/提案評価・理由・確信度・ID・SHA256を読み戻して一致確認。未保存23件（前回保存後22＋新1）。編集8件の再確認待ち、原本変化等の保留を保持。既承認保存済みIDは再提案せず、既存Notion行の承認/保存/反映結果は変更なし。評価保存は別タスク。

全23回顧を点検。ヒルノハンブルクのS保留RG-0507edb8a0cf/RG-e9ba3638ac61を維持し再提案しない。前有利/馬場恩恵とラップ失速なしや競られて再加速を併記するAは追加根拠なしで降格しない。Fは能力評価困難として扱い、未勝利勝ちのみを理由に下げない。[点検ログ](grade-screening-log.json)・[過去判断](prior-decisions.json)。

## 取得・照合・準備

- 通常HTTP4GET全200、馬別履歴3頭36走＋結果1ページ取得。2照合は保存済み結果を再利用。拒否・リトライ・UA偽装・プロキシ切替なし。[原応答gzip・URL・時刻・SHA256](requests.json)。取得済み馬の再取得なし。
- 馬名・生年月日、新馬までの掲載範囲、全列/空セル、集計16/2/18出走・着別内訳一致。可視ページ送り・取消除外・中止・非レース行なし。掲載中央履歴の確認であり、地方海外を含む生涯完全性/JRA公式とは主張しない。[範囲検証](coverage-check.json)。
- 結果3照合で正式名・日付・場・芝ダート距離・本人着順・アプリ本人馬番一致。ヒルノハンブルク最新結果は2026/12/13中山10R師走ステークスL・ダ1800稍重16着で、先頭回顧シトリンS京都ダ1900良9着とは別。結果順序で回顧へ割り当てず、別レースとして保留。ビッグチャン新馬15着、ベイビーベリッシモ新馬12着も本文の年/着順省略を配列順で補完しない。[照合](result-checks.json)。
- 保存公式2頭3回顧を既存matcherで照合：official-history-not-current2、generic-without-own-finish1、確定0。[計画](matching-plan.json)・[元根拠](cached-history-provenance.json)。第三者を公式資料に偽装しない。JRA定期疎通なし。
- 新規適用準備0件。未紐付け6記録を第三者領域へ追加、累計555件保留。正式名・本文/本人着順・年・同名複数等の未解消と公式専用適用手順の未対応が残るため適用準備完了と数えない。[作業候補](staged-unlinked-reviews.json)。

## 16:30共通引継ぎ・再開位置

紐付け保存累計25,630、旧未適用5件/2頭維持。次の不変batch-108、本回追加なし。停止フラグ不変・日中DB0。第三者555件を公式専用runnerへ投入しない。評価保存は別のNotion明示承認タスク、既保存31件は再適用しない。

次は[next-horses](next-horses.json)残り13頭から。今回3頭は再取得せず資料再利用。メトロポリターナ除外。403/429の回は同一サイト追加取得・リトライ停止。

検証：原応答/保存資料ハッシュ一致、ZIP不変、本文/評価/紐付け/配列位置不変、既保存ID除外・候補重複なし、Notion未チェック・読み戻し一致。DB読み書き0件。
"""
(P/'README.md').write_text(text);dump('validation.json',{'rawHashesMatch':True,'reusedResultHashesMatch':True,'zipUnchanged':True,'originalsAndOrderPreserved':True,'completedIdsExcluded':True,'notionUncheckedReadbackMatches':True,'dbReads':0,'dbWrites':0})
