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
master=json.loads((R/'.local/day-preparation-20261230-1612/master.json').read_text());by={h['name']:h for h in master['horses']};lfile=P.parent/'latest.json';l=json.loads(lfile.read_text());carried=[]
for file in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/file).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);carried.append({'id':c['id'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(carried)==26;dump('carried-candidates-recheck.json',carried);s['notionSynced']=True;s['officialReviewCasesChecked']=3;s['originalChangedGradeHolds']=sum(c['originalMatches']!=1 for c in carried);dump('summary.json',s)
c=cs[0];r=c['original'];text="# 2026/12/30 16:12 再開：1頭9走・評価1候補\n\n最新main ad398e9と引継ぎ・承認履歴・停止フラグを確認。16:15期限に合わせ1頭へ縮小。Firestore接続・読み書き0件、公開データ・採点式・保存予想・既存不変バッチは変更なし。\n\n|候補ID|馬名|対象レース・コース|現在評価|提案評価|回顧原文|理由|確信度|\n|---|---|---|---|---|---|---|---|\n"
esc=lambda x:str(x).replace('&','&amp;').replace('|','&#124;').replace('\n','<br>')
text+='|'+'|'.join(map(esc,[c['id'],c['horseName'],r['name']+' '+r['track'],r['eval'],c['proposedGrade'],r['comment'],c['reason'],c['confidence']]))+'|\n'
text+="""
[Notion承認台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)へ重複IDがないことを照合して未チェック追加、原文全文・評価・理由・確信度・SHA256を読み戻して一致確認。評価は自動変更せず承認待ち。未保存26件。既存原本変化2件・Notion編集保留を維持。

取得はルグランシャリオ1頭9走、通常HTTP1GET200。新馬の結果1照合は保存済み本文を再利用し追加GETなし。馬名・生年月日・新馬までの掲載範囲、集計9出走/着別内訳・全列/空セルを確認。取消除外・中止・可視ページ送り・非レース行なし。地方海外を含む全生涯履歴や公式資料とは主張しない。[原応答gzip・URL・時刻・ハッシュ](requests.json)／[範囲検証](coverage-check.json)。

結果は本人15着、正式名・日付・場・ダート1600・アプリ本人馬番一致。ただし本文は着順/年明示なしで配列順だけの確定はしない。[結果照合](result-checks.json)。

全7回顧を点検。砂かぶり/3着と差なしのB、後ろすぎて度外視のF、ジリ足Dは維持。Fを能力評価困難として扱い、未勝利勝ちだけによる降格なし。[点検ログ](grade-screening-log.json)。

保存公式1頭3回顧を既存matcherで再照合、本人着順不足2件・同条件複数出走1件で確定0。[計画](matching-plan.json)。新規適用準備0件、未紐付け4記録を第三者領域へ追加、累計490件保留。公式専用runnerへ投入しない。JRA定期疎通なし、UA偽装/プロキシ切替/リトライなし。

## 16:30共通引継ぎ

今回保存0・保存累計25,630、旧未適用5件/2頭維持。次の不変バッチbatch-108、本回追加なし。評価保存は別のNotion承認タスク。次は[next-horses](next-horses.json)残り40頭から。今回馬は取得済みとして再利用しメトロポリターナ除外。403/429時は同一サイト追加取得停止。

原応答/再利用結果ハッシュ一致、公開ZIP不変、本文/評価/リンク/順序不変、既承認ID除外・Notion未チェックを検証。DB読書0件。
"""
(P/'README.md').write_text(text);dump('validation.json',{'rawHashesMatch':True,'zipUnchanged':True,'notionUncheckedReadbackMatches':True,'originalsAndOrderPreserved':True,'dbReads':0,'dbWrites':0})
