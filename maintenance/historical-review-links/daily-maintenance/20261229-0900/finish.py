import json,pathlib,hashlib,datetime,subprocess,gzip
P=pathlib.Path(__file__).resolve().parent;R=P.parents[3];dump=lambda n,x:(P/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n');master=json.loads((R/'.local/day-preparation-20261229/master.json').read_text());by={h['name']:h for h in master['horses']};l=json.loads((R/'maintenance/historical-review-links/daily-maintenance/latest.json').read_text());pending=[]
for file in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/file).read_text())['candidates']:
  matches=[r for r in by[c['horseName']]['races'] if r==c['original']];same=[r for r in by[c['horseName']]['races'] if r.get('comment')==c['original'].get('comment') and r.get('name')==c['original'].get('name')];pending.append({'id':c['id'],'horseName':c['horseName'],'originalMatches':len(matches),'status':'unchanged' if len(matches)==1 else 'hold-public-original-changed','sameTextCurrentReviews':same if len(matches)!=1 else []})
assert len(pending)==16;dump('carried-candidates-recheck.json',pending);changed=[c for c in pending if c['originalMatches']!=1];print('changed pending',[(c['id'],c['horseName']) for c in changed]);cs=json.loads((P/'grade-candidates.json').read_text())['candidates'];esc=lambda s:str(s).replace('&','&amp;').replace('|','&#124;').replace('\r','').replace('\n','<br>')
text='# 2026/12/29 09時：次の3頭を取得・評価2候補\n\n最新main 2102a02、AGENTS.mdなし、CONTINUE/README/batches/backlog/remaining/pause・Notion承認レシートを確認。Firestore接続・読書0。公開ZIP/索引/採点式/保存予想は不変。\n\n## 新規評価候補・承認待ち\n\n|候補ID|馬名|対象レース・コース|現在評価|提案評価|回顧原文|理由|確信度|\n|---|---|---|---|---|---|---|---|\n'
for c in cs:text+='|'+'|'.join(map(esc,[c['id'],c['horseName'],c['original']['name']+' '+c['original']['track'],c['original']['eval'],c['proposedGrade'],c['original']['comment'],c['reason'],c['confidence']]))+'|\n'
text+='''
Notionへ2件を未チェックで新規登録し、全文・評価・理由・SHA256を読み戻し一致確認。既存承認/保存状態は変更なし。未保存候補は計16件（既存14＋新規2）。ラヴノー新馬Sとルグランヴァン2勝Sは12/16の保留を維持し再提案しない。Fは能力評価困難として保持。[全28回顧点検](grade-screening-log.json)／[承認台帳](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)。

## 取得・照合・準備を分けた実績

- HTTP6件：未取得のモルニケ・ラヴノー・ルグランヴァン3頭の履歴31走、履歴の実リンクから新馬の結果本文3ページ。全て200。通常HTTPを1件ずつ、UA偽装/プロキシ切替/リトライなし。UTF-8厳密復号、馬名・表列数・空セル保持・結果リンク同一性確認。URL・取得時刻・原応答gzip・SHA256は[requests](requests.json)。indexリンクでも結果本文が返っており、実際の結果表と正式名を検証した。
- 第三者結果3件：本人着順・日付・開催場・距離・馬場・アプリ馬番/馬名/出馬表を一致確認。[結果照合](result-checks.json)。略称の部分一致は確定根拠に使わない。モルニケの最新12/20出走はアプリ未収録であり、回顧配列から前走日を決めない。
- 保存公式3頭を再利用して未紐付け2回顧を既存matcherで照合。公式履歴の鮮度条件で2件とも `official-history-not-current`、確定0。[matching-plan](matching-plan.json)。11/17のみのルグランヴァン新馬は年を補完しないため既存スクリプトの照合対象外。新取得スポーツナビを公式資料へ偽装せず、公式専用適用バッチへ投入しない。
- **新規の適用準備0件**。第三者作業領域3回顧を追加、累計417件。ただし全履歴完全性・移籍/海外/非レース行・集計鮮度の検証は未完了で全3件保留。可視範囲とページ送り検出は[coverage-check](coverage-check.json)。新馬結果が一致しても公式照合済み/適用準備済みとは数えない。

## 16:30共通引継ぎ・再開位置

紐付け保存累計25,630、旧未適用5件/2頭を保持。新しい不変バッチなし、次はbatch-108。停止フラグ未変更。評価保存は別の承認タスク担当。前回の保存RG-ea7b8c2da24aを再提案せず、Notion編集提案2件の再確認待ちも維持。

持越し候補を最新公開ZIPと照合すると、RG-e9afeb8e08fd・RG-5e029451c094の2件は原文回顧全体が変化していた。本文自体は同じでも紐付けが更新された可能性があるため、古い候補を上書きせず再照合待ちとして保持。全16件のうち元回顧完全一致14件、変化2件。[再照合記録](carried-candidates-recheck.json)。Notion側の既存行は変更していない。

次は[next-horses](next-horses.json)のヴァンドーム。今回取得3頭を繰り返し取得しない。その後は保存済み結果の実リンクと未確認一覧から次の馬へ進む。メトロポリターナ除外。直近出走予定の新規公開更新は未確認で、取得可能な未確認キューを進めた。403/429なら同一サイトのその回の追加取得停止。JRA定期疎通なし。
''';(P/'README.md').write_text(text)
# Snapshot only: existing immutable batches and approvals are not rewritten.
for f in ['batches.json','backlog-status.json','remaining-horses.json','db-write-pause.json']:
 path=R/'maintenance/historical-review-links'/f;json.loads(path.read_text())
checks=json.loads((P/'result-checks.json').read_text());assert all(c.get('appCardExists') for c in checks);newids={c['id'] for c in cs};done={c['id'] for c in json.loads((R/'maintenance/review-grade-audit/notion-approvals/completed.json').read_text())['completed']};assert not newids&done
assert hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest()==json.loads((P/'source-input.json').read_text())['zipSha256']
dump('validation.json',{'dbReads':0,'dbWrites':0,'notionCreated':2,'notionReadbackMatched':True,'pendingOriginalsVerified':14,'pendingOriginalsChangedHeld':2,'newImmutableBatches':0,'appCardsMatched':3,'bodyGradeOrderUnchanged':True,'officialPrepared':0,'thirdPartyHeld':3,'publicZipSha256':hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest()})
latest=R/'maintenance/historical-review-links/daily-maintenance/latest.json';l['gradeRecheckHolds']=[c['id'] for c in changed];l['applyHandoff']='New apply-ready0; saved25630; old pending5/2horses. Third-party stage417, not apply-ready. Pending grades16 including changed-original2 and Notion-edited2, no auto grade changes; DB0.';l['stagedUnlinkedReviewsCumulative']=417;latest.write_text(json.dumps(l,ensure_ascii=False,indent=2)+'\n')
for f in ['CONTINUE.md','README.md']:
 path=R/'maintenance/historical-review-links'/f;path.write_text(path.read_text()+'\n12/29 09時：スポーツナビ3頭31走＋結果3件取得、全28回顧点検。評価2候補を未チェックでNotion追記、未保存計16（最新公開原本変化2は再照合待ち）。新規適用準備0、第三者作業候補3追加・累計417。旧未適用5件/2頭・保存累計25,630保持、DB0。[原文・引継ぎ](daily-maintenance/20261229-0900/README.md)。\n')
dump('artifact-sha256.json',{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(P.iterdir()) if p.is_file() and p.name!='artifact-sha256.json'})
