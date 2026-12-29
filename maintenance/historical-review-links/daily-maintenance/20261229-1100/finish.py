from pathlib import Path
import json,gzip,hashlib,subprocess,datetime
P=Path(__file__).resolve().parent;R=P.parents[3];N=R/'maintenance/review-grade-audit/notion-approvals';dump=lambda n,x:(P/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n');export=json.loads((P/'notion-export.json').read_text());created=json.loads(json.loads((P/'notion-create-response.json').read_text())['content'][0]['text'])['pages'];readback=json.loads(json.loads((P/'notion-readback.json').read_text())['content'][0]['text']);assert not readback['has_more'] and len(readback['results'])==len(created)==4
for c in export['candidatesToRegister']:
 page=next(p for p in created if p['properties']['候補ID']==c['id']);row=next(r for r in readback['results'] if r['候補ID']==c['id']);assert row['承認してDB更新']=='__NO__';assert all(row[k]==v for k,v in page['properties'].items());assert row['内容SHA256']==c['contentSha256']
cfile=N/'candidates.json';rfile=N/'rows.json';cd=json.loads(cfile.read_text());rd=json.loads(rfile.read_text());oldids={c['id'] for c in cd['candidates']};missing=[c for c in export['candidatesToRegister'] if c['id'] not in oldids]
# Allow report regeneration without re-registering existing candidates or duplicating rows.
for c in export['candidatesToRegister']:
 old=next((x for x in cd['candidates'] if x['id']==c['id']),None)
 if old:assert old==c
cd['candidates']+=missing;oldpages={p['id'] for p in rd['pages']};rd['pages'] += [p for p in created if p['id'] not in oldpages];cfile.write_text(json.dumps(cd,ensure_ascii=False,indent=2)+'\n');rfile.write_text(json.dumps(rd,ensure_ascii=False,indent=2)+'\n')
latest=R/'maintenance/historical-review-links/daily-maintenance/latest.json';l=json.loads(latest.read_text());master=json.loads((R/'.local/day-preparation-20261229-1100/master.json').read_text());by={h['name']:h for h in master['horses']};pending=[]
for file in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/file).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);pending.append({'id':c['id'],'horseName':c['horseName'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(pending)==20;assert sum(c['originalMatches']==1 for c in pending)==18;dump('carried-candidates-recheck.json',pending)
done={c['id'] for c in json.loads((N/'completed.json').read_text())['completed']};candidates=json.loads((P/'grade-candidates.json').read_text())['candidates'];assert not {c['id'] for c in candidates}&done
for c in candidates:assert sum(r==c['original'] for r in by[c['horseName']]['races'])==1
s=json.loads((P/'summary.json').read_text());s['notionSynced']=True;s['officialReviewCasesChecked']=sum(json.loads((P/'matching-plan.json').read_text())['report']['counts'].values());s['originalChangedGradeHolds']=2;dump('summary.json',s)
# Verify response integrity and leave saved masters/app data entirely unchanged.
for req in json.loads((P/'requests.json').read_text()):
 if req.get('file') and req.get('sha256'):
  raw=gzip.decompress((P/req['file']).read_bytes());assert hashlib.sha256(raw).hexdigest()==req['sha256']
assert hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest()==json.loads((P/'source-input.json').read_text())['zipSha256']
checks=json.loads((P/'result-checks.json').read_text());assert len(checks)==3 and sum(c['appCardMatches'] for c in checks)==2;assert not next(c for c in checks if c['horseName']=='ヴァンドーム')['appCardMatches']
for p in json.loads((P/'cached-history-provenance.json').read_text()):assert hashlib.sha256((R/p['file']).read_bytes()).hexdigest()==p['sha256']
esc=lambda x:str(x).replace('&','&amp;').replace('|','&#124;').replace('\r','').replace('\n','<br>');text='''# 2026/12/29 11時：次の3頭48走を取得・評価4候補

最新main c2a3359、AGENTS.mdなし、CONTINUE/README/batches/backlog/remaining/pauseと最新承認履歴を確認。Firestore接続・読み取り・書き込み0。公開索引・公開ZIP・アプリ・採点式・保存予想は変更なし。直近予定の公開出馬表は12/28より後のものがなく、既存の未取得キューからヴァンドーム、保存結果の実リンクから未取得で回顧数の多いロッシニアーナ・ワイドラトゥールへ進めた。

## 新規の評価見直し候補（全て承認待ち）

|候補ID|馬名|対象レース・コース|現在評価|提案評価|回顧原文|理由|確信度|
|---|---|---|---|---|---|---|---|
'''
for c in candidates:text+='|'+'|'.join(map(esc,[c['id'],c['horseName'],c['original']['name']+' '+c['original'].get('track',''),c['original']['eval'],c['proposedGrade'],c['original']['comment'],c['reason'],c['confidence']]))+'|\n'
text+='''
4件を[Notion承認台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)へ新規・未チェックで作成し、原文全文/評価/理由/確信度/候補ID/SHA256を読み戻して一致確認。未保存候補は計20件（持越し16＋新4）。原本変化のリリードリーマー/ドリームコア2件と、Notionの提案編集2件は引き続き再照合/再確認待ち。既存Notion行の承認・保存・反映結果は変更していない。

全45回顧を点検。[点検ログ](grade-screening-log.json)。ロッシニアーナの清里特別/未勝利B、ワイドラトゥールのスワンS A、ヴァンドーム白嶺S Aは既承認を保持。3頭のS保留も過去記録を尊重して今回再提案しない。Fは能力を評価しにくい回顧として保持。未勝利勝ちという理由だけで下げない。

## 取得・照合・準備

- **取得**：通常HTTPで1件ずつ6GET。馬別履歴3頭48走、実リンクから対象結果3ページ、全て200。UA偽装・プロキシ変更・リトライなし。[URL/時刻/原応答gzip/SHA256](requests.json)。今回の対象結果と一致する保存済み200応答は見つからず、同じ取得済み馬の再取得はなし。
- **履歴範囲**：[coverage-check](coverage-check.json)。馬名タイトル/生年月日/新馬までの可視履歴/全列数・空セルを確認。集計の出走数21・8・19と履歴48行、1/2/3/その他着順内訳が全て一致。可視のページ送りなし、今回の表に取消・除外・転入転出等の非レース行なし。掲載中央履歴の範囲は確認したが、地方海外を含む生涯全履歴やJRA公式資料とは偽装しない。
- **第三者結果照合3件**：[result-checks](result-checks.json)。履歴と結果の本人着順・日付・開催場・距離/馬場を確認。ロッシニアーナ立夏Sとワイドラトゥール最新スワンSはアプリ馬番/馬名/出馬表も一致。正式名を生応答から保存し、略称の部分一致や配列順だけで確定しない。スワンSの複数年出走は引き続き保留。
- **ヴァンドーム新馬は保留**：2023/12/3阪神5Rの結果に本人9着がある一方、アプリの同日出馬表に本人なし。回顧も「12/3」で年省略・本人着順なし。結果だけから年やレースIDを補完せず、出馬表を勝手に修正しない。
- **保存公式の再利用照合8回顧**：2頭の旧完全公式履歴を再利用したが、既存matcherは全8件を `official-history-not-current` とし確定0。[matching-plan](matching-plan.json)／[元根拠・ハッシュ](cached-history-provenance.json)。ヴァンドーム新馬は明示年がなく照合対象外。ロッシニアーナの公式完全履歴は保存バッチに見つからず、第三者資料から公式履歴を作り上げない。JRAへの定期疎通は行わない。
- **新規の適用準備0件**。未紐付け17回顧を第三者作業領域へ追加し累計434件。ただし個別の正式名・本人着順・同名複数・年省略・資料矛盾等と公式専用適用手順への未対応が残るため、全て未適用/保留。[作業候補](staged-unlinked-reviews.json)。掲載範囲確認・結果照合をDB適用準備完了と数えない。

## 16:30共通引継ぎ・再開位置

紐付け保存累計25,630、旧未適用5件/2頭は維持。新しい不変バッチはなし、次はbatch-108。DB停止フラグと既存バッチ・承認履歴は不変。適用は既存の公式照合済み未適用だけを最新DBと照合し、第三者作業434件を無理に公式用runnerへ投入しない。評価保存は別のNotion承認タスク。

次は[next-horses](next-horses.json)の未取得53頭から続行。保存済み結果内の実リンク・馬名を照合して作ったキューで、既取得馬とメトロポリターナを除外。今回の3頭は再取得せず再利用し、同じ取得困難馬を繰り返さない。13時の次回ではこのキューと今回17回顧の未照合結果候補を併用する。403/429時はその回の同一サイト追加取得を止める。
''';(P/'README.md').write_text(text)
l['applyHandoff']='New apply-ready0; saved25630; old pending5/2horses. Sportsnavi stage434 (new17), not official apply-ready. Grade pending20, public-original changed2 and Notion-edited2 held. DB0.';latest.write_text(json.dumps(l,ensure_ascii=False,indent=2)+'\n')
for f in ['CONTINUE.md','README.md']:
 p=R/'maintenance/historical-review-links'/f;line='12/29 11時：スポーツナビ3頭48走＋結果3件取得、45回顧点検。評価4件をNotionへ未チェック追加、未保存計20。第三者作業17追加・累計434、適用準備0。出馬表本人なしのヴァンドーム新馬は保留。旧未適用5件/2頭・保存累計25,630保持、DB0。[原文一覧・引継ぎ](daily-maintenance/20261229-1100/README.md)。'
 if line not in p.read_text():p.write_text(p.read_text()+'\n'+line+'\n')
dump('validation.json',{'dbReads':0,'dbWrites':0,'newNotionRows':4,'notionReadbackMatched':True,'existingNotionRowsUnchanged':True,'pendingOriginalMatches':18,'pendingOriginalChangesHeld':2,'rawResponseHashesVerified':True,'coverageSummaryAndFinishCountsVerified':3,'resultCasesChecked':3,'appCardsMatched':2,'missingHorseInAppCardHeld':1,'officialPreparedReviews':0,'thirdPartyStagedReviews':17,'newImmutableBatches':0,'publicZipUnchanged':True});print('completed report')
