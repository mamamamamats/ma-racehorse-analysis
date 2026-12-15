"""Extract review candidates from public ZIP only; never assign/apply grades."""
from pathlib import Path
import json,zipfile,hashlib,csv,gzip,collections,re
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent
source=ROOT/'keiba-data.json.zip';z=zipfile.ZipFile(source);master=json.loads(z.read(z.namelist()[0]))
# Preserve explicit previous approval/hold history. No previous decision is overwritten.
prior={}
for f in sorted((ROOT/'maintenance/review-grade-audit').rglob('*.json')):
 if OUT in f.parents:continue
 try:d=json.loads(f.read_text())
 except (ValueError,UnicodeError):continue
 items=d if isinstance(d,list) else d.get('updates',[])+d.get('approvedProposals',[]) if isinstance(d,dict) else []
 for u in items:
  if not isinstance(u,dict) or not isinstance(u.get('original'),dict) or not u.get('horseName'):continue
  if not(u.get('approval') or u.get('status') in ['saved','keep','unchanged','rejected']):continue
  r=u['original'];k=(u['horseName'],r.get('name',''),r.get('track',''),r.get('comment',''));prior.setdefault(k,[]).append({'id':u.get('id'),'status':u.get('status'),'proposedGrade':u.get('proposedGrade'),'savedGrade':u.get('savedGrade'),'approval':u.get('approval'),'source':str(f.relative_to(ROOT))})
favorable=['展開が向いた','展開と馬場が向いた','馬場が向いた','前残り','前有利','内前有利','マイペース','どスロー','完璧な競馬','うまくハマ','上手くハマ','時計早くない','時計速くない','時計遅い','ペース楽','ペース遅すぎ']
strong=['不利受け','不利を受け','不利あり','不利あ','出遅れ','ロスあり','大外','時計優秀','時計も優秀','時計早い','時計速い','ラップ優秀','ラップも優秀','ラップは優秀','展開向かず','展開が向かず','展開不向き']
groups={}
for h in master['horses']:
 for i,r in enumerate(h.get('races',[])):
  if str(r.get('eval','')).strip().upper()!='S':continue
  if not('未勝利'in r.get('name','') or r.get('raceRef',{}).get('grade')=='un'):continue
  key=(h['name'],r.get('name',''),r.get('track',''),r.get('comment',''));cid='RG-'+hashlib.sha256(json.dumps(list(key),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()[:12]
  if key in groups:groups[key]['sourceIndices'].append(i);groups[key]['originals'].append(r);continue
  grade=r.get('raceRef',{}).get('grade');name=r.get('name','');classification='要確認' if ('2勝未勝利'in name or grade and grade!='un') else '未勝利表記'
  f=[p for p in favorable if p in r.get('comment','')];s=[p for p in strong if p in r.get('comment','')]
  bucket='分類確認' if classification=='要確認' else '有利条件・時計の記述あり' if f and not s else '有利条件と強さの記述が混在' if f and s else '不利・時計・ラップ等の記述あり' if s else '原文の個別確認'
  groups[key]={'id':cid,'horseName':h['name'],'sourceIndices':[i],'original':r,'originals':[r],'proposedGrade':None,'reviewDirection':'原則A以下で再検討。例外的Sを残すには具体的根拠を確認。','status':'extracted-awaiting-review-not-approved','classification':classification,'screeningGroup':bucket,'matchedFavorablePhrases':f,'matchedStrongPhrases':s,'screeningIsGradeDecision':False,'date':r.get('raceRef',{}).get('date') or r.get('date') or r.get('raceDate') or '', 'previousDecisions':prior.get(key,[])}
candidates=list(groups.values());order={'有利条件・時計の記述あり':0,'有利条件と強さの記述が混在':1,'原文の個別確認':2,'不利・時計・ラップ等の記述あり':3,'分類確認':4};candidates.sort(key=lambda x:(order[x['screeningGroup']],x['horseName'],x['id']))
counts=collections.Counter(x['screeningGroup'] for x in candidates);physical=sum(len(x['sourceIndices']) for x in candidates)
summary={'source':'public-keiba-data.json.zip','sourceZipSha256':hashlib.sha256(source.read_bytes()).hexdigest(),'sourceExportedAt':master['exportedAt'],'sourceSnapshots':'includes successful public per-horse patches through Dec15','physicalReviews':physical,'uniqueCandidateIds':len(candidates),'horses':len(set(x['horseName'] for x in candidates)),'groups':dict(counts),'ambiguousDuplicateGroups':sum(len(x['sourceIndices'])>1 for x in candidates),'candidatesWithPreviousDecision':sum(bool(x['previousDecisions']) for x in candidates),'dbReads':0,'dbWrites':0,'gradeChanges':0,'automaticGradeProposals':False}
(OUT/'candidates.json').write_text(json.dumps({'schemaVersion':1,'summary':summary,'candidates':candidates},ensure_ascii=False,indent=2)+'\n')
(OUT/'source-selection.json.gz').write_bytes(gzip.compress(json.dumps({'sourceZipSha256':summary['sourceZipSha256'],'candidates':[{'id':x['id'],'horseName':x['horseName'],'sourceIndices':x['sourceIndices'],'originals':x['originals']} for x in candidates]},ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
(OUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
fields=['候補ID','馬名','レース名','開催日','コース','現在評価','提案評価','確認区分','原文中の有利条件等','原文中の不利/強さ等','過去判断','回顧原文']
def values(x):
 r=x['original'];return [x['id'],x['horseName'],r.get('name',''),x['date'],r.get('track',''),'S','未判定（原則A以下を検討）',x['screeningGroup'],'・'.join(x['matchedFavorablePhrases']),'・'.join(x['matchedStrongPhrases']),'あり・以前の判断を維持して再確認' if x['previousDecisions'] else '',r.get('comment','')]
with (OUT/'candidates.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(fields);w.writerows(values(x) for x in candidates)
def esc(s):return str(s).replace('|','\\|').replace('\r','').replace('\n','<br>')
parts=[]
for start in range(0,len(candidates),100):
 chunk=candidates[start:start+100];file=f'candidates-{start//100+1:02}.md';parts.append((file,len(chunk)))
 lines=[f'# 未勝利S見直し候補 {start+1}–{start+len(chunk)}','','抽出・原文確認用。語句による確認順の整理で、評価の自動判定ではありません。提案評価未確定・DB未変更。','','|'+'|'.join(fields)+'|','|'+'|'.join('---' for _ in fields)+'|']
 for x in chunk:lines.append('|'+'|'.join(esc(v) for v in values(x))+'|')
 (OUT/file).write_text('\n'.join(lines)+'\n')
lines=['# 未勝利戦のS評価：見直し候補抽出','','ユーザー方針：未勝利戦のSは原則付けない。全体でもSは例外的な評価とし、具体的な強さの根拠を確認する。年内の採点式・重みは変更しない。','','公開ZIPだけを読み、未勝利と書かれたSを全件抽出。**評価変更案の確定やDB反映は行っていない。** 未勝利という理由だけで一律Bにはせず、A/B/C/Fの適切な評価を本文・条件・具体的根拠から確認する。過去の据置・承認は記録を残し、新たな承認まで変更しない。','',f"- 抽出：{physical:,}回顧／{len(candidates):,}候補ID・{summary['horses']:,}頭",f"- 分類確認：{counts.get('分類確認',0)}件（例：2勝未勝利、紐付け先クラスとの矛盾）",f"- 同じ原文等の重複グループ：{summary['ambiguousDuplicateGroups']}件。配列順で自動更新しない。",f"- 過去判断の記録あり：{summary['candidatesWithPreviousDecision']}候補。以前の指示を参照。",'- DB読み取り0・書き込み0、評価・公開JSON・採点式変更0。','','## 確認の順番','','下記は文字列一致による整理。否定・複合的文脈や実際の時計を判定するものではなく、有利条件の記述があっても強い馬を機械的に下げない。具体的な走破時計・ラップの数値自体はこの整理で強さ判定していない。','','|区分|候補数|','|---|---|']
for k,v in counts.items():lines.append(f'|{k}|{v}|')
lines+=['','## 原文付き一覧','','全候補は[CSV](candidates.csv)／[JSON](candidates.json)。各Markdownも提案欄・理由の材料・回顧原文全文を同じ行に掲載。提案欄は未判定。','']
for file,n in parts:lines.append(f'- [{file}：{n}件]({file})')
lines+=['','## 次の判断','','展開が向いた・時計が速くない等を確認する群から、本文を個別に読んで変更案を作り、ユーザー承認後のみ保存する。例外的Sの維持にも客観的時計・ラップ・不利克服等を確認し、根拠が曖昧ならS据置の自動承認とはしない。分類や対象レースに矛盾があれば先に保留する。','','抽出は `python maintenance/review-grade-audit/20261215-maiden-s/extract.py` で再現。元ZIPが更新された場合、過去ファイルを上書きせず新しい日付ディレクトリに保存する。']
(OUT/'README.md').write_text('\n'.join(lines)+'\n');print(json.dumps(summary,ensure_ascii=False))
