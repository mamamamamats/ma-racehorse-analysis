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
master=json.loads((R/'.local/day-preparation-20261230-0900/master.json').read_text());by={h['name']:h for h in master['horses']};lfile=P.parent/'latest.json';l=json.loads(lfile.read_text());carried=[]
for file in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/file).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);carried.append({'id':c['id'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(carried)==23;dump('carried-candidates-recheck.json',carried);s['notionSynced']=True;s['officialReviewCasesChecked']=0;s['originalChangedGradeHolds']=sum(c['originalMatches']!=1 for c in carried);dump('summary.json',s)
esc=lambda x:str(x).replace('&','&amp;').replace('|','&#124;').replace('\r','').replace('\n','<br>')
text="""# 2026/12/30 09時：3頭17走取得・新規評価1候補

最新main 0c3f677、AGENTS.mdなし、CONTINUE/README/batches/backlog/remaining/pause、最新承認・Notion記録、12/20取得方針と12/29引継ぎを確認。最初のgit pullはHTTP503、次の通常pullで最新main一致を確認。別タスクの変更と既存不変バッチ・承認履歴を保持。Firestore接続・読取・書込0件。公開索引・ZIP・アプリ・採点式・保存予想は変更なし。

公開出馬表に12/28以降の予定がないため、次の未取得キューからエルリオ、クールフィールド、サバイバルトゥルーへ進んだ。メトロポリターナ除外。

## 新規の評価見直し候補（承認待ち）

|候補ID|馬名|対象レース・コース|現在評価|提案評価|回顧原文|理由|確信度|
|---|---|---|---|---|---|---|---|
"""
for c in cs:text+='|'+'|'.join(map(esc,[c['id'],c['horseName'],c['original']['name']+' '+c['original'].get('track',''),c['original']['eval'],c['proposedGrade'],c['original']['comment'],c['reason'],c['confidence']]))+'|\n'
text+="""
[Notion承認台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)の既存IDと照合して、1件を未チェック追加。回顧全文・現在/提案評価・理由・確信度・ID・SHA256を同じ行に保持し、読み戻し一致を確認。未保存は計23件。原本変化・Notion編集の既存保留は維持。評価は確信度によらず自動変更しない。

全12回顧を点検。短文で後方位置だけを示す回顧から一律の引上げ/引下げはしない。未勝利勝ちを理由とする降格なし。Fは能力評価困難として扱う。[点検ログ](grade-screening-log.json)。

## 取得・照合・準備

- 取得は馬別プロフィール3件17走、通常HTTP3GET全200。拒否・再試行・UA偽装・プロキシ切替なし。[原応答gzip・URL・時刻・SHA256](requests.json)。同じ取得済み馬の再取得なし。
- 3頭の馬名・生年月日・新馬までの掲載範囲、列数/空セル、集計出走数・着別内訳を検証。クールフィールドの最新行は**中止**。数値着順5件＋中止1件＝6出走で集計と一致する。中止は取消・除外や転出入の非レース行と区別し、数値着順を捏造しない。可視ページ送り・取消除外・非レース行なし。掲載中央履歴の範囲確認であり、地方海外を含む全生涯完全性・公式資料とは主張しない。[範囲検証](coverage-check.json)。
- 新馬の結果3照合は、保存済み2ページを再利用（エルリオ/サバイバルトゥルーは同じ結果）。結果本文の正式名・日付・場・距離/馬場・本人着順・アプリ出馬表本人馬番が一致。[結果照合](result-checks.json)。配列順・消去法・略称だけでは回顧へ割り当てない。
- 保存公式バッチ内に今回3頭の履歴は見つからず、公式履歴を第三者資料で偽造しない。公式matcherは履歴0・更新0。[オフライン計画](matching-plan.json)。JRA定期疎通は行わない。
- **新規適用準備0件**。未紐付け12回顧を第三者作業領域へ追加し累計462件。個別の正式名・年・本人着順・同名複数出走、公式専用適用手順の未対応が残るため全て保留。中央履歴掲載範囲の検証を適用準備完了とは数えない。[作業候補](staged-unlinked-reviews.json)。

## 16:30共通引継ぎ・再開位置

保存累計25,630件、旧未適用5件/2頭を保持。次の不変バッチbatch-108、本回の追加なし。DB停止フラグは変更せず、日中はDB0。第三者作業462件を公式専用runnerへ投入しない。評価保存は別のNotion明示承認タスク。

次は[next-horses](next-horses.json)の残り47頭から。今回3頭は取得済みとして再利用し、取得困難馬だけを反復しない。403/429が出た回は同一サイト追加取得・再試行停止。

検証：原応答ハッシュ・再利用結果ハッシュ一致、公開ZIP不変、本文/評価/リンク/配列位置不変、新規ID重複なし、Notion未チェック・読み戻し一致。DB読書0件。
"""
(P/'README.md').write_text(text)
dump('validation.json',{'rawHashesMatch':True,'reusedResultHashesMatch':True,'zipUnchanged':True,'originalsAndOrderPreserved':True,'notionUncheckedReadbackMatches':True,'dbReads':0,'dbWrites':0})
