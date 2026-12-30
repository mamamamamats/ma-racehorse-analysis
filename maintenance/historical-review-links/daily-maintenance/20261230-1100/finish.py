from pathlib import Path
import json,gzip,hashlib,datetime,subprocess
P=Path(__file__).resolve().parent;R=P.parents[3];dump=lambda n,v:(P/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n');N=R/'maintenance/review-grade-audit/notion-approvals';e=json.loads((P/'notion-export.json').read_text());created=json.loads(json.loads((P/'notion-create-response.json').read_text())['content'][0]['text'])['pages'];readback=json.loads(json.loads((P/'notion-readback.json').read_text())['content'][0]['text']);assert len(readback['results'])==2 and not readback['has_more'];cd=json.loads((N/'candidates.json').read_text());rd=json.loads((N/'rows.json').read_text());done={c['id'] for c in json.loads((N/'completed.json').read_text())['completed']}
for c in e['candidatesToRegister']:
 assert c['id'] not in done and c['id'] not in {x['id'] for x in cd['candidates']};page=next(p for p in created if p['properties']['候補ID']==c['id']);row=next(x for x in readback['results'] if x['候補ID']==c['id']);assert row['承認してDB更新']=='__NO__';assert all(row[k]==v for k,v in page['properties'].items());cd['candidates'].append(c);rd['pages'].append(page)
(N/'candidates.json').write_text(json.dumps(cd,ensure_ascii=False,indent=2)+'\n');(N/'rows.json').write_text(json.dumps(rd,ensure_ascii=False,indent=2)+'\n')
for req in json.loads((P/'requests.json').read_text()):
 if req.get('file'):assert hashlib.sha256(gzip.decompress((P/req['file']).read_bytes())).hexdigest()==req['sha256']
for c in json.loads((P/'result-checks.json').read_text()):assert hashlib.sha256(gzip.decompress((R/c['resultFile']).read_bytes())).hexdigest()==c['rawSha256']
assert hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest()==json.loads((P/'source-input.json').read_text())['zipSha256']
hs=json.loads(gzip.decompress((P/'app-review-input.json.gz').read_bytes()));s=json.loads((P/'summary.json').read_text());cs=json.loads((P/'grade-candidates.json').read_text())['candidates'];assert all(next(h for h in hs if h['name']==c['horseName'])['races'][c['sourceIndex']]==c['original'] for c in cs)
# Preserve all pending originals and report public source conflicts without overwriting.
master=json.loads((R/'.local/day-preparation-20261230-1100/master.json').read_text());by={h['name']:h for h in master['horses']};lfile=P.parent/'latest.json';l=json.loads(lfile.read_text());carried=[]
for file in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/file).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);carried.append({'id':c['id'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(carried)==25;dump('carried-candidates-recheck.json',carried);s['notionSynced']=True;s['officialReviewCasesChecked']=3;s['originalChangedGradeHolds']=sum(c['originalMatches']!=1 for c in carried);dump('summary.json',s)
esc=lambda x:str(x).replace('&','&amp;').replace('|','&#124;').replace('\r','').replace('\n','<br>')
coverage=json.loads((P/'coverage-check.json').read_text());s['fetchedActualStarts']=sum(c['aggregateStarts'] for c in coverage);s['withdrawalExclusionRows']=sum(c['withdrawalExclusionRows'] for c in coverage);dump('summary.json',s)
text="""# 2026/12/30 11時：3頭24行取得・評価2候補

最新main 92e56c8、AGENTS.mdなし、CONTINUE/README/batches/backlog/remaining/pause・最新承認/Notion記録・12/20方針と09時引継ぎを確認。他タスクのアプリ変更と既存不変バッチを保持。公開索引・ZIP・採点式・保存予想は変更なし。Firestore接続・読取・書込0件。

直近予定の公開出馬表は12/28以降なし。次の未取得キューからスタートレイン、タナハシ、ナデシコへ進んだ。メトロポリターナ除外。

## 評価見直し候補（全て承認待ち）

|候補ID|馬名|対象レース・コース|現在評価|提案評価|回顧原文|理由|確信度|
|---|---|---|---|---|---|---|---|
"""
for c in cs:text+='|'+'|'.join(map(esc,[c['id'],c['horseName'],c['original']['name']+' '+c['original'].get('track',''),c['original']['eval'],c['proposedGrade'],c['original']['comment'],c['reason'],c['confidence']]))+'|\n'
text+="""
2件を[Notion台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)へ未チェック追加。既存候補IDの重複なし、原文全文・評価・理由・確信度・ID・SHA256を読み戻して一致確認。未保存計25件。既存承認/保存状態・反映結果は変更なし。原本変化2件とNotion編集による既存保留は維持。

全18回顧を点検。スタートレイン新馬Sは過去保留ID RG-9b5ea7e8cd10 を保持し再提案しない。Fは能力評価困難とし、ナデシコ新馬の致命的出遅れ/度外視可能、タナハシ除外等の記録を維持。未勝利勝ちだけを理由とする降格なし。[点検ログ](grade-screening-log.json)・[過去判断](prior-decisions.json)。

## 取得・照合・準備

- 取得：通常HTTP3GET全200。馬別プロフィール3頭24履歴行、**実出走22走＋取消1行＋除外1行**。拒否・リトライ・UA偽装・プロキシ切替なし。[原応答gzip・URL・時刻・SHA256](requests.json)。
- 掲載中央履歴の馬名/生年月日、新馬までの範囲、全列数と空セル、集計数・着別内訳が一致。スタートレインの取消とタナハシの除外を数値着順として扱わず、集計9/9/4出走と区別。可視ページ送り・転出入等の非レース行なし。地方海外を含む生涯完全性やJRA公式とは主張しない。[範囲検証](coverage-check.json)。
- 新馬結果3照合は保存済み3ページを再利用し、新規結果取得0。正式名・日付・場・芝ダート距離・本人着順・アプリ出馬表本人馬番が一致。[照合](result-checks.json)。未紐付け回顧に本文の本人着順や明示年がない場合、結果の順序だけで割り当てない。
- 保存公式履歴1頭3回顧を既存matcherで再照合、全3件 `official-history-not-current`、確定0。[計画](matching-plan.json)・[根拠](cached-history-provenance.json)。他2頭の公式履歴は保存バッチになく、第三者から作り上げない。JRA定期疎通なし。
- **新規適用準備0件**。未紐付け12記録を第三者作業領域に追加、累計474件。ここには取消/除外本文の2記録も含むため実レースの紐付け件数ではない。取消/除外を数値着順のレースへ変換せず保留。正式名・年・本文・本人着順・同名複数出走の未解消と公式専用適用手順の未対応があり、全て未適用。[作業候補](staged-unlinked-reviews.json)。

## 16:30共通引継ぎ・再開位置

紐付け保存累計25,630、旧未適用5件/2頭保持。次はbatch-108、本回追加なし。DB停止フラグ・既存不変バッチ不変。第三者作業474件を公式専用runnerへ投入しない。評価は別のNotion承認確認タスクでのみ保存。

次は[next-horses](next-horses.json)残り44頭から。取得済み馬とメトロポリターナを再取得しない。403/429が出た回は同一サイト追加取得を停止する。

検証：原応答/保存結果のハッシュ一致、公開ZIP不変、元本文/評価/紐付け/配列位置不変、新規候補重複なし、Notion未チェック・読み戻し一致。DB読み書き0件。
"""
(P/'README.md').write_text(text)
dump('validation.json',{'rawHashesMatch':True,'reusedResultHashesMatch':True,'zipUnchanged':True,'originalsAndOrderPreserved':True,'notionUncheckedReadbackMatches':True,'dbReads':0,'dbWrites':0})
