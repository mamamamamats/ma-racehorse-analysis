from pathlib import Path
import json,zipfile,re,hashlib,gzip,collections,datetime
ROOT=Path(__file__).resolve().parents[3];O=Path(__file__).parent
z=zipfile.ZipFile(ROOT/'keiba-data.json.zip');m=json.loads(z.read(z.namelist()[0]));hs={h['name']:h for h in m['horses']};audit=json.load(open(ROOT/'maintenance/review-grade-audit/20261215-maiden-s/candidates.json'))['candidates']
fav=re.compile(r'(?:展開|馬場)(?:が|は|も)?向(?:いた|いて)|(?:展開と馬場|馬場と展開)が向(?:いた|いて)|(?:前|内前|前残り)有利(?:な|の)展開|前残りの展開|楽な展開|完璧な競馬')
strong=re.compile(r'刺さ|もたれ|よれ|斜行|せり|ラップ.*悪く|タイム.*悪く|向かず|向かない|向いて(?:い)?な|不向|必要|ハマれば|捲|まく|競り|進路.*切り|タフな|失速していない|失速しない|悪くない時計|ラップも悪くな|地力|力上位|力上|しぶと|粘り強|良い足|いい足|いい脚|良い脚|着差以上|向いてどうか|向いたか[？?]|向いていたか[？?]|向いた印象|完璧な競馬(?:する|すれば|できれば|なら)|不利|ロス|詰ま|詰[めま]られ|出遅|出負|スタート(?:悪(?!くな)|遅|イマイチ)|躓|接触|大外|外を回|外回|折り合|かかっ|掛かっ|加速ラップ|優秀|好時計|好タイム|時計(?:速い|早い)|能力|強[いくかさ]|力(?:見せ|みせ|示|を見せ)|持続力|余裕|余力|圧勝|大差|大きく離|かなり離|突き放|ノーステッキ|追わず|持ったまま|馬なり|脚余|足余|抜け出し(?:早|が早)|早め(?:に)?先頭|ハイペース|早めに(?:仕掛|動)|勝ち馬|他馬|上位馬|[5-9５-９]馬身|\d{2}馬身|レコード|坂で|坂も|評価でき|評価した|ラップ.*(?:速|早|良|いい|よい)|時計.*(?:優|速|早|悪くない)|ラスト.*(?:速|早|優)|上がり.*(?:優|速|早)')
# '時計早くない' is a negative assessment, never a positive exception.
def exception_text(s):
 return re.sub(r'時計(?:は|も)?(?:早|速)くな(?:い|かった)|時計(?:は|も)?早くなってどうか','',s)
updates=[];held=[]
for x in audit:
 matched=[r for r in hs.get(x['horseName'],{}).get('races',[]) if all(r.get(k,'')==x['original'].get(k,'') for k in ['name','track','comment'])]
 reason=None
 if len(matched)!=1 or matched[0].get('eval')!='S':reason='最新公開データ変更/重複のため再確認'
 elif x['classification']=='要確認' or matched[0].get('raceRef',{}).get('grade') not in [None,'','un']:reason='クラス分類を確認'
 elif x.get('previousDecisions'):reason='以前の判断を確認'
 elif not fav.search(matched[0].get('comment','')):reason='対象馬の有利展開等の明記が不足'
 else:
  ex=strong.search(exception_text(matched[0].get('comment','')))
  if ex:reason='強さ・不利・他馬記述等の混在で要確認：'+ex.group()
 if reason:held.append({**x,'holdReason':reason});continue
 r=matched[0];updates.append({'id':x['id'],'horseName':x['horseName'],'original':r,'status':'apply','proposedGrade':'B','reason':'対象馬に有利な展開・馬場/完璧な競馬が明記され、強い時計・不利克服等の例外根拠が見つからないため、ユーザー指示に従いS→B。','approval':{'type':'user-explicit','scope':'基本展開向いたと書いてあるのはSから下げる。判断に迷うもの以外は更新して大体B。','dateJST':'2026-12-16'}})
selection={'exportedAt':m['exportedAt'],'horses':[hs[n] for n in dict.fromkeys(u['horseName'] for u in updates)]};b=gzip.compress(json.dumps(selection,ensure_ascii=False,separators=(',',':')).encode(),mtime=0);(O/'source-selection.json.gz').write_bytes(b)
plan={'schemaVersion':1,'source':str((O/'source-selection.json.gz').relative_to(ROOT)),'sourceSha256':hashlib.sha256(b).hexdigest(),'sourcePublicZipSha256':hashlib.sha256((ROOT/'keiba-data.json.zip').read_bytes()).hexdigest(),'approvalInstruction':'基本展開向いたと欠いてあるのはSから下げてください。判断に迷うもの以外は更新して大体Bで','updates':updates,'selectionDefinition':{'favorableRegex':fav.pattern,'holdExceptionRegex':strong.pattern,'negativeClockTextRemovedBeforeExceptionCheck':True,'scope':'previous extracted 1320 maiden-S candidates, fresh public ZIP revalidation; S->B only'}}
(O/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n');(O/'held.json').write_text(json.dumps(held,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'applyReviews':len(updates),'horses':len(selection['horses']),'held':len(held),'holds':dict(collections.Counter(x['holdReason'].split('：')[0] for x in held))},ensure_ascii=False))
def esc(s):return str(s).replace('|','\\|').replace('\n','<br>')
lines=['# 有利展開が明記された未勝利S：承認済み変更計画','','ユーザーの条件付き承認に基づくS→B。原文・クラス・例外表現を確認し、判断が割れる記述は保留。DB反映結果は実行レシートを参照。','','|ID|馬名|レース|変更|理由|回顧原文|','|---|---|---|---|---|---|']
for u in updates:lines.append('|'+ '|'.join(esc(s) for s in [u['id'],u['horseName'],u['original']['name'],'S→B',u['reason'],u['original'].get('comment','')])+'|')
(O/'approved-list.md').write_text('\n'.join(lines)+'\n')
heldlines=['# 保留：評価未変更','','有利展開の明記不足と、強さ・不利等で判断に迷うものを区別。ユーザー判断まで変更しない。','','|ID|馬名|レース|現在|保留理由|回顧原文|','|---|---|---|---|---|---|']
for u in held:heldlines.append('|'+ '|'.join(esc(s) for s in [u['id'],u['horseName'],u['original']['name'],'S',u['holdReason'],u['original'].get('comment','')])+'|')
(O/'held-list.md').write_text('\n'.join(heldlines)+'\n')
