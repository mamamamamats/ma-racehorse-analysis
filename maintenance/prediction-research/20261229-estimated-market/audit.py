import pathlib,gzip,json,re,runpy,hashlib,collections
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];collect=runpy.run_path(str(R/'scripts/update-ticket-calibration.py'))['collect'];records,meta=collect(R);T=runpy.run_path(str(R/'maintenance/historical-review-links/daily-maintenance/20261220-sportsnavi-start/extract-history.py'))['Tables'];found={};holds=[]
for f in sorted((R/'maintenance/historical-review-links/daily-maintenance').glob('*/*.html.gz')):
 try:
  raw=gzip.decompress(f.read_bytes());s=raw.decode('utf8',errors='strict')
 except (UnicodeError,OSError):continue
 if '<title>競馬 - ' not in s:continue
 parser=T();parser.feed(s);ts=[t for t in parser.tables if t and len(t[0])>=8 and [c['text'] for c in t[0]][:3]==['着順','枠番','馬番'] and 'オッズ' in t[0][7]['text']]
 if len(ts)!=1:continue
 table=ts[0];rows=[]
 for row in table[1:]:
  if len(row)!=len(table[0]):continue
  match=re.fullmatch(r'(\d+)\(([\d.]+)\)',row[7]['text']);name=re.split(r'[牡牝セ騸]\d',row[3]['text'])[0]
  if not match or not row[2]['text'].isdigit() or not row[0]['text'].isdigit():continue
  rows.append({'num':int(row[2]['text']),'name':name,'finish':int(row[0]['text']),'odds':float(match[2])})
 key={(h['num'],h['name'],h['finish']) for h in rows}
 matches=[r for r in records if {(h['num'],h['name'],h['finish']) for h in r['runners']}==key and len(rows)==len(r['runners'])]
 if len(matches)!=1:continue
 r=matches[0];text=re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',s));date=f"{r['date'][:4]}年{int(r['date'][4:6])}月{int(r['date'][6:])}日"
 if date not in text:continue
 x={'raceId':r['raceId'],'date':r['date'],'engine':r['engine'],'runners':[{**h,'odds':next(o['odds'] for o in rows if o['num']==h['num'])} for h in r['runners']],'payouts':r['payouts'],'file':str(f.relative_to(R)),'sha256':hashlib.sha256(raw).hexdigest(),'timing':'post-race-final-not-preoff'}
 if r['raceId'] in found and [h['odds'] for h in x['runners']]!=[h['odds'] for h in found[r['raceId']]['runners']]:holds.append(r['raceId']);continue
 found[r['raceId']]=x
out=[v for k,v in found.items() if k not in holds];(P/'full-field-final-odds.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');(P/'audit.json').write_text(json.dumps({'fullFieldRaces':len(out),'engines':dict(collections.Counter(r['engine'] for r in out)),'conflicts':holds,'preoff':False,'dbReads':0,'dbWrites':0},indent=2)+'\n');print((P/'audit.json').read_text())
