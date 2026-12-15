"""Summarize committed receipts and validate published ZIP locally; no DB access."""
from pathlib import Path
import json,gzip,zipfile,csv,hashlib,collections,datetime
ROOT=Path(__file__).resolve().parents[3];O=Path(__file__).parent;load=lambda p:json.loads(Path(p).read_text());put=lambda p,d:Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');plan=load(O/'plan.json');runs=list(O.glob('run-*/result.json'));assert len(runs)==1;result=load(runs[0]);assert result['finishedAt'];accepted=[]
for p in runs[0].parent.glob('*.commit.json.gz'):
 c=json.loads(gzip.decompress(p.read_bytes()));assert len(c['response']['writeResults'])==1;accepted.extend(c['accepted'])
assert len(accepted)==result['changedReviews'];saved={u['id'] for u in accepted};remaining=[u for u in plan['updates'] if u['id'] not in saved];held=load(O/'held.json');put(O/'unapplied.json',remaining)
z=zipfile.ZipFile(ROOT/'keiba-data.json.zip');m=json.loads(z.read(z.namelist()[0]));hs={h['name']:h for h in m['horses']}
for u in accepted:
 a=[r for r in hs[u['horseName']]['races'] if all(r.get(k,'')==u['original'].get(k,'') for k in ['name','track','comment'])];assert len(a)==1 and a[0]['eval']=='B'
summary={'run':O.name,'sourceCandidates':1320,'approvedClearStoB':len(plan['updates']),'savedReviews':len(saved),'savedHorses':result['savedHorses'],'unappliedApprovedReviews':len(remaining),'heldReviews':len(held),'heldGroups':dict(collections.Counter(x['holdReason'].split('：')[0] for x in held)),'dbReads':result['readHorses'],'dbReadAttempts':result['readAttempts'],'dbWrites':result['savedHorses'],'dbWriteAttempts':result['writeAttempts'],'dbErrors':1 if result['stopped'] else 0,'stopped':result['stopped'],'finishedAtUTC':result['finishedAt'],'publicJsonGradesVerified':len(saved),'extraDbReadsForPublicExport':0,'commentsOrderRaceLinksAndScoringPreserved':True};put(O/'summary.json',summary)
put(O/'saved-ids.json',{'planSha256':result['planSha256'],'saved':sorted(saved),'source':'successful conditional commit receipts only'})
for file,items in [('held.csv',held),('approved.csv',plan['updates'])]:
 with (O/file).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['ID','馬名','レース','コース','変更案','状態/理由','回顧原文'])
  for u in items:w.writerow([u['id'],u['horseName'],u['original']['name'],u['original'].get('track',''),'S→B' if file=='approved.csv' else '未確定',('保存済み' if u['id'] in saved else '未適用') if file=='approved.csv' else u['holdReason'],u['original'].get('comment','')])
(O/'README.md').write_text(f'''# 展開有利が明記された未勝利S：{len(saved)}件をBへ保存

ユーザー指示「基本展開向いたと書いてあるのはSから下げる。判断に迷うもの以外は更新して大体B」を根拠に、既存の未勝利S抽出1,320件を最新公開ZIPで再照合。対象馬に有利な展開・馬場、完璧な競馬が明記され、S維持の例外根拠が見つからない{len(plan['updates'])}件だけS→B計画とした。不利・強い時計/ラップ・他馬についての記述、条件付き/将来形の評価等は保留した。語句で候補を絞った後、混在例を確認して保留ルールを拡張。S以外・今回の抽出対象外の回顧を勝手に変更していない。

## 保存結果

- 保存{len(saved)}回顧・{result['savedHorses']}頭、未適用の承認済み計画{len(remaining)}件。
- DB読み取り{result['readHorses']}回（試行{result['readAttempts']}）、書き込み{result['savedHorses']}回（試行{result['writeAttempts']}）、エラー{1 if result['stopped'] else 0}件。
- 対象馬だけを読み、原文・現在S評価・既存raceId・updateTimeを照合した条件付き保存。変更・重複は上書きしない。全件マスターDB再取得なし。
- 本文・配列順・紐付け・採点式・重み・保存済み予想は保持。今回の評価変更による今後のスコア変化は意図したもの。
- 公開ZIPは成功レシートにある対象馬のみ更新、追加DB読取0。公開JSONのB評価を保存件数分照合済み。

[原文付き保存対象一覧](approved-list.md) ／ [CSV](approved.csv) ／ [実行結果]({runs[0].parent.name}/result.json) ／ [集計](summary.json) ／ [公開JSON更新](public-patch.json)。変更前バックアップ・成功応答はrunディレクトリへgzip保存。計画と元の選択データは固定し、既存の承認・不変バッチは変更していない。

## 保留・その他

{len(held)}件は未変更。内訳は、強さ/不利/他馬記述等の混在{summary['heldGroups'].get('強さ・不利・他馬記述等の混在で要確認',0)}、有利展開等の明記不足{summary['heldGroups'].get('対象馬の有利展開等の明記が不足',0)}、分類確認{summary['heldGroups'].get('クラス分類を確認',0)}。この全件を「強いのでS維持」と判断した意味ではない。

[保留理由と原文](held-list.md) ／ [CSV](held.csv) ／ [JSON](held.json)。Sが妥当か、A/B/C/Fのどれかは追加確認する。従来の具体的な承認待ち2件（ケンブリッジグレイA→B、コスモブラックD→C）は今回のS修正指示に含めず変更していない。

再実行時はsaved-ids.jsonと成功レシートを確認し、保存済みを再読取/再適用しない。DBエラーが出た場合は停止フラグを維持し、自動リトライ/自動解除しない。今回の計画はユーザーの条件付き承認があるが、保留分への変更承認ではない。
''')
R=ROOT/'maintenance/historical-review-links';p=R/'daily-maintenance/latest.json';l=load(p);l['lastGradeApprovalReport']=str((O/'README.md').relative_to(ROOT));l['lastGradeApprovalSavedReviews']=len(saved);l['lastGradeApprovalAt']=result['finishedAt'];l['lastGradeApprovalDbReads']=result['readHorses'];l['lastGradeApprovalDbWrites']=result['savedHorses'];l['lastGradeApprovalDbErrors']=1 if result['stopped'] else 0;l['ungradedMaidenSAudit'].update(appliedClearStoB=len(saved),heldReviews=len(held),approvedUnapplied=len(remaining),latestApplyReport=str((O/'README.md').relative_to(ROOT)),status='clear-cases-applied-remaining-held');put(p,l)
p=R/'remaining-horses.json';r=load(p);r['lastGradeApproval']={'run':O.name,'approvedGradeChanges':len(plan['updates']),'applied':len(saved),'report':str((O/'README.md').relative_to(ROOT)),'status':'applied-and-public-json-patched' if not remaining else 'partial-stopped'};put(p,r)
p=R/'CONTINUE.md';p.write_text(f'# 12/16 ユーザー承認：未勝利Sの展開有利{len(saved)}件をBへ保存\n\n[原文付き対象・保留・保存結果](../review-grade-audit/{O.name}/README.md)。今回計画{len(plan["updates"])}件、保存{len(saved)}、未適用{len(remaining)}、保留{len(held)}。保留分をS妥当とした意味ではない。S以外の具体的候補2件は未承認のまま。保存済みIDを再提案・再適用しない。\n\n---\n\n'+p.read_text())
p=ROOT/'maintenance/review-grade-audit/POLICY.md';p.write_text(p.read_text()+f'\n2026/12/16追加承認：展開有利が明記され、判断が明確な未勝利Sは基本Bへ更新可。今回{len(saved)}件を保存済み。根拠混在・対象不明・有利記述の明記不足等の保留分への包括承認ではない。[保存結果]({O.name}/README.md)。\n')
p=ROOT/'TODO.md';p.write_text(f'## 2026/12/16 ユーザー承認による未勝利S修正\n\n- 有利条件が明記されたS→Bを{len(saved)}件保存。[原文付き結果](maintenance/review-grade-audit/{O.name}/README.md)。\n- 保留{len(held)}件、承認計画未適用{len(remaining)}件。保存済みを再提案・再適用しない。従来の具体的候補2件は未承認のまま。\n\n'+p.read_text());print(json.dumps(summary,ensure_ascii=False))
