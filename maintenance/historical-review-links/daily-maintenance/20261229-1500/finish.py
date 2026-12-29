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
master=json.loads((R/'.local/day-preparation-20261229-1500/master.json').read_text());by={h['name']:h for h in master['horses']};lfile=P.parent/'latest.json';l=json.loads(lfile.read_text());carried=[]
for file in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/file).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);carried.append({'id':c['id'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(carried)==22;dump('carried-candidates-recheck.json',carried);s['notionSynced']=True;s['officialReviewCasesChecked']=9;s['originalChangedGradeHolds']=sum(c['originalMatches']!=1 for c in carried);dump('summary.json',s)
esc=lambda x:str(x).replace('&','&amp;').replace('|','&#124;').replace('\r','').replace('\n','<br>');text='''# 2026/12/29 15時：3頭32走を取得・評価2候補

最新main 5c940c7、AGENTS.mdなし、CONTINUE/README/batches/backlog/remaining/pause、最新評価承認・Notion台帳、12/20取得方針と11時引継ぎを確認。Firestore接続・読み取り・書き込み0件。既存バッチ・承認履歴を保持し、公開索引・ZIP・アプリ・採点式・保存予想は変更なし。

直近予定の公開出馬表は12/28より後のものがなく、次の未取得キューからトーアジョウトウ、ショーモッシュ、ロイヤルカスタマーへ進めた。メトロポリターナは除外。

## 評価見直し候補（全て承認待ち）

|候補ID|馬名|対象レース・コース|現在評価|提案評価|回顧原文|理由|確信度|
|---|---|---|---|---|---|---|---|
'''
for c in cs:text+='|'+'|'.join(map(esc,[c['id'],c['horseName'],c['original']['name']+' '+c['original'].get('track',''),c['original']['eval'],c['proposedGrade'],c['original']['comment'],c['reason'],c['confidence']]))+'|\n'
text+='''
[Notion承認台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)の既存IDを照合し、2件を未チェックで追加。原文全文・評価・理由・確信度・ID・SHA256を読み戻して一致確認。既存行は変更せず、未保存候補は計22件。原本変化2件は引き続き再照合待ち。今回の評価も自動変更しない。

全31回顧を点検。ショーモッシュの承認済みA/BとトーアジョウトウのS保留3件は保持。Fは能力評価困難として扱い、未勝利勝ちだけを理由に下げない。[点検ログ](grade-screening-log.json)・[過去判断](prior-decisions.json)。

## 取得・照合・準備

- 取得：通常HTTP4GET全200。馬別履歴3頭32走＋対象結果1ページ。対象結果2件は保存済み同一ページを再利用。UA偽装・プロキシ切替・リトライなし。[原応答gzip・URL・時刻・SHA256](requests.json)。
- 掲載中央履歴の馬名、生年月日、新馬までの範囲、全列と空セル、集計出走数・着別内訳32行が一致。可視ページ送りなし、取消除外・転入転出の非レース行なし。地方海外を含む生涯全履歴やJRA公式とは主張しない。[範囲検証](coverage-check.json)。
- 結果3件の本人着順・日付・場・距離/馬場とアプリ本人馬番を確認。[結果照合](result-checks.json)。トーアジョウトウとショーモッシュの新馬は同じ保存結果を再利用。ロイヤルカスタマーの最新結果は東京ダ1600で、未紐付け本文先頭の東京ダ2100とは異なる。結果の順序から回顧へ割り当てず保留。今回の評価候補とも別レース。
- 保存公式2頭9回顧を再利用し既存matcherで照合、全9件 `official-history-not-current`、確定0。[計画](matching-plan.json)・[根拠](cached-history-provenance.json)。JRAへの定期疎通は不要として実施せず。
'''
text+=f"- 新規適用準備0件。未紐付け{s['stagedUnlinkedReviews']}件を第三者作業領域へ追加し累計{s['stagedUnlinkedReviewsCumulative']}件。正式名・年・本人着順・同名複数・矛盾の個別確認と公式専用適用手順の未対応が残るため全て保留。作業候補を適用準備完了とは数えない。[作業領域](staged-unlinked-reviews.json)。\n"
text+='''
## 16:30共通引継ぎ・再開位置

保存累計25,630、旧未適用5件/2頭を保持。今回の適用可能バッチ追加なし、次はbatch-108。停止フラグを変更せず、日中タスクはDB0。第三者作業候補を公式専用runnerへ投入しない。評価保存はNotionの明示チェックを確認する別タスクのみ。

次は[next-horses](next-horses.json)の残り50頭から続行。今回3頭は取得済みとして再取得せず保存資料を再利用。拒否403/429が出た回は同一サイト追加取得を停止する。

検証：原応答ハッシュ、公開ZIP不変、候補原文/評価/リンク/配列位置不変、既承認ID除外、Notion重複なし・未チェック・読み戻し一致を確認。DB読書0件。
'''
(P/'README.md').write_text(text);dump('validation.json',{'rawHashesMatch':True,'zipUnchanged':True,'originalsAndOrderPreserved':True,'notionUncheckedReadbackMatches':True,'duplicateNewIds':0,'dbReads':0,'dbWrites':0});dump('artifact-sha256.json',{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(P.iterdir()) if f.is_file() and f.name!='artifact-sha256.json'});print(s)
