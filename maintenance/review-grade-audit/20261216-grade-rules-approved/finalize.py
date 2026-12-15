"""Offline receipt/public JSON validation and handoff, no DB reads."""
from pathlib import Path
import json,gzip,zipfile,collections,csv
ROOT=Path(__file__).resolve().parents[3];O=Path(__file__).parent;load=lambda p:json.loads(Path(p).read_text());put=lambda p,d:Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');plan=load(O/'plan.json');runfiles=list(O.glob('run-*/result.json'));assert len(runfiles)==1;result=load(runfiles[0]);assert result['finishedAt'];accepted=[]
for f in runfiles[0].parent.glob('*.commit.json.gz'):
 c=json.loads(gzip.decompress(f.read_bytes()));assert len(c['response']['writeResults'])==1;accepted.extend(c['accepted'])
assert len(accepted)==result['changedReviews'];saved={u['id'] for u in accepted};remaining=[u for u in plan['updates'] if u['id'] not in saved];held=load(O/'held.json');put(O/'saved-ids.json',{'planSha256':result['planSha256'],'saved':sorted(saved)});put(O/'unapplied.json',remaining)
z=zipfile.ZipFile(ROOT/'keiba-data.json.zip');master=json.loads(z.read(z.namelist()[0]));horses={h['name']:h for h in master['horses']}
for u in accepted:
 matches=[r for r in horses[u['horseName']]['races'] if all(r.get(k,'')==u['original'].get(k,'') for k in ['name','track','comment'])];assert len(matches)==1 and matches[0]['eval']==u['proposedGrade']
kept=load(O/'kept-examples.json')
for u in kept:
 matches=[r for r in horses[u['horseName']]['races'] if all(r.get(k,'')==u['original'].get(k,'') for k in ['name','track','comment'])];assert len(matches)==1 and matches[0]['eval']=='S'
bygrade=dict(collections.Counter(u['proposedGrade'] for u in accepted));byrule=dict(collections.Counter(u['rule'] for u in accepted));summary={'run':O.name,'scope':'all current S reviews across classes','plannedReviews':len(plan['updates']),'savedReviews':len(saved),'savedHorses':result['savedHorses'],'savedGrades':bygrade,'savedRules':byrule,'approvedUnapplied':len(remaining),'heldReviews':len(held),'keptExplicitExamples':len(kept),'dbReads':result['readHorses'],'dbReadAttempts':result['readAttempts'],'dbWrites':result['savedHorses'],'dbWriteAttempts':result['writeAttempts'],'dbErrors':1 if result['stopped'] else 0,'stopped':result['stopped'],'finishedAtUTC':result['finishedAt'],'publicJsonVerified':len(saved),'extraDbReadsForPublicExport':0};put(O/'summary.json',summary)
with (O/'approved.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['ID','馬名','レース','コース','本人着順','変更','状態','理由','回顧原文'])
 for u in plan['updates']:w.writerow([u['id'],u['horseName'],u['original']['name'],u['original'].get('track',''),u['finishEvidence']['used'],'S→'+u['proposedGrade'],'保存済み' if u['id'] in saved else '未適用',u['reason'],u['original'].get('comment','')])
with (O/'held.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['ID','馬名','レース','現在評価','保留理由','回顧原文'])
 for u in held:w.writerow([u['id'],u['horseName'],u['original']['name'],'S',u['reason'],u['original'].get('comment','')])
(O/'README.md').write_text(f'''# ユーザー追加基準：S評価{len(saved)}件をA/Bへ保存

ユーザー指示：「着差以上に評価できない」は着差に惑わされずB。1着以外で悲観する必要がないものはA、ただしスムーズな競馬の記載があればB。1着以外のSは原則禁止。1着で独立したプラス根拠3点以上なら例外的Sを許容。

## 適用と判断

全クラスの現在Sだけを公開ZIPから確認。現在A/B/C/D/Fには変更を加えていない。本人着順は本文冒頭の本人着順（既存HistoricalReviewMatcher.finish）と保存済み公式本人着順を利用し、矛盾なら保留。コーナー位置や勝ち馬の着順を本人着順にしない。

優先順位：

1. 「着差以上に評価できない」をBとする。圧勝や良い時計が併記されてもユーザー指定の否定評価を優先。
2. 非勝利＋「悲観する必要がない」→A。ただし実際のスムーズ記載→B。「スムーズなら」等の仮定・他馬だけのスムーズは除外。
3. その他の非勝利Sは上限A。追加の明確な有利展開/スムーズと、強さ/不利などの反対材料がない場合はB。

一般の上限Aは「Aの根拠を新たに認定した」という意味ではなく、既存Sを最小限の幅で抑えたもの。A/B以下の詳細再評価は別途可能。Sを3点で自動付与/昇格する仕組みは導入していない。

## 保存結果

- {len(saved)}回顧・{result['savedHorses']}頭を保存。内訳A={bygrade.get('A',0)}、B={bygrade.get('B',0)}。
- DB読み取り{result['readHorses']}回・書き込み{result['savedHorses']}回、エラー{1 if result['stopped'] else 0}。承認計画の未適用{len(remaining)}件。
- 原文・現在評価・既存raceId・updateTimeを照合した条件付き保存。本文・順序・紐付け・採点式・重み・保存済み予想は変更していない。対象馬以外のDB読み取りなし。
- 公開ZIPは成功レシートから対象馬だけ更新。追加DB読取0、保存済み評価を件数分照合。変更前バックアップと成功応答はrunディレクトリへgzip保存。

[原文付き分割一覧](list-index.md) ／ [全件](approved-list.md) ／ [CSV](approved.csv) ／ [集計](summary.json) ／ [実行結果]({runfiles[0].parent.name}/result.json) ／ [公開JSON更新](public-patch.json)。保存済みIDを再適用しない。エラー時は停止フラグを維持して再試行しない。

## アウダーシア

未勝利Sはユーザー指定例として維持。**原文は「スローペースの展開が向いた」**であり、展開不向きの根拠とは扱わない。折り合い難を抱えて勝ったこと、加速ラップ、能力を示した記載がある。ただしこれを独立3事実と自動認定したわけではなく、今回の指定例としての維持。

新馬戦は本人2着を確認できるためS→A。未勝利以外のスプリングS（1着）には今回の直接変更条件なし。

## 保留・次回

変更条件が確定しない{len(held)}件と、アウダーシアの指定例は未変更。[保留CSV](held.csv) ／ [JSON](held.json)。着順不明はS非勝利と断定しない。残る1着Sが妥当と認定した意味でもなく、独立したプラス根拠の個別確認が必要。

従来の具体的な未承認候補2件（ケンブリッジグレイA→B、コスモブラックD→C）は対象外。既にA/Dなので今回変更していない。年内の採点式・重みは維持。
''')
R=ROOT/'maintenance/historical-review-links';p=R/'daily-maintenance/latest.json';l=load(p);l['lastGradeApprovalReport']=str((O/'README.md').relative_to(ROOT));l['lastGradeApprovalSavedReviews']=len(saved);l['lastGradeApprovalAt']=result['finishedAt'];l['lastGradeApprovalDbReads']=result['readHorses'];l['lastGradeApprovalDbWrites']=result['savedHorses'];l['lastGradeApprovalDbErrors']=1 if result['stopped'] else 0;l['latestGradeRuleApplication']={'report':str((O/'README.md').relative_to(ROOT)),'saved':len(saved),'A':bygrade.get('A',0),'B':bygrade.get('B',0),'held':len(held),'unapplied':len(remaining)};put(p,l)
p=R/'remaining-horses.json';r=load(p);r['lastGradeApproval']={'run':O.name,'approvedGradeChanges':len(plan['updates']),'applied':len(saved),'report':str((O/'README.md').relative_to(ROOT)),'status':'applied-and-public-json-patched' if not remaining else 'partial-stopped'};put(p,r)
p=R/'CONTINUE.md';p.write_text(f'# 12/16 追加基準反映：S→A/Bを{len(saved)}件保存\n\n[原文付き対象・根拠・保存結果](../review-grade-audit/{O.name}/README.md)。非勝利Sは原則A以下、着差以上評価不可はB、悲観不要はA（実際スムーズならB）。アウダーシア未勝利は指定例S維持、原文は展開向き。保存済みを再適用しない。従来の未承認候補2件は変更なし。\n\n---\n\n'+p.read_text())
p=ROOT/'maintenance/review-grade-audit/POLICY.md';p.write_text(p.read_text()+f'\n2026/12/16追加基準：着差以上に評価できない→B（着差・圧勝等より否定評価を優先）。1着以外＋悲観不要→A、実際スムーズならB。非勝利Sは原則禁止し上限A。1着＋独立したプラス3点以上なら例外的Sを許容、機械的な3語カウントや自動S昇格はしない。アウダーシア未勝利Sは指定例として維持。ただし原文は展開向き。[保存結果]({O.name}/README.md)。\n')
p=ROOT/'TODO.md';p.write_text(f'## 2026/12/16 追加評価基準\n\n- S→A/Bを{len(saved)}件保存（A={bygrade.get("A",0)}、B={bygrade.get("B",0)}）。[原文付き結果](maintenance/review-grade-audit/{O.name}/README.md)。保存済みを再適用しない。\n- 非勝利S原則禁止、着差以上評価不可B、悲観不要A/スムーズB。アウダーシア未勝利は指定例S維持。\n\n'+p.read_text());print(json.dumps(summary,ensure_ascii=False))
