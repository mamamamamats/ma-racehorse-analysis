import pathlib,json,subprocess,time,gzip,hashlib,email.utils,datetime,re
w=pathlib.Path(__file__).parent;queue=json.loads((w/'fresh-profile-queue.json').read_text());items=json.loads((w/'fetches.json').read_text());done={x['horseName'] for x in items};holds=[];requestlog=[];n=len(items)
source=pathlib.Path('maintenance/historical-review-links/daily-maintenance/20261209-recovery/parse-official-pages.py').read_text();ns={};exec(source[:source.index('rawdir, outdir =')],ns);Page=ns['Page']
for x in queue:
 if x['name'] in done:continue
 if (w/'network-stop.json').exists():break
 time.sleep(1.5);n+=1;key='profile-%03d'%n;url=x['url'];c=subprocess.run(['curl','--max-time','30','-sS','-D',str(w/(key+'.headers')),'-o',str(w/(key+'.html')),'-w','%{http_code}',url],capture_output=True,text=True);status=c.stdout;raw=(w/(key+'.html')).read_bytes() if (w/(key+'.html')).exists() else b'';headers=(w/(key+'.headers')).read_bytes();dates=[a.split(':',1)[1].strip() for a in headers.decode(errors='replace').splitlines() if a.lower().startswith('date:')];meta={'key':key,'horseName':x['name'],'url':url,'urlProvenance':'official-weekend-starting-list','capturedAt':email.utils.parsedate_to_datetime(dates[-1]).isoformat() if dates else datetime.datetime.now(datetime.timezone.utc).isoformat(),'httpStatus':int(status) if status.isdigit() else status,'htmlSha256':hashlib.sha256(raw).hexdigest()};requestlog.append(meta)
 if status!='200':
  (w/'network-stop.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2));print('STOP HTTP',status,x['name'],flush=True);break
 try:
  p=Page();p.feed(raw.decode('cp932',errors='strict'));heading=next(t for t in p.headings if t.startswith('競走馬情報 '));assert re.match('競走馬情報 '+re.escape(x['name'])+r'\s+[A-Za-z]',heading),heading;t=next(t for t in p.tables if t and t[0][:3]==['年月日','場','レース名']);assert len(t[0])==14;rows=[]
  for r in t[1:]:
   assert len(r)==14 and re.fullmatch(r'20\d{2}年\d+月\d+日',r[0]),r
   if r[5].isdigit():rows.append(r)
   else:assert r[2] in ('JRAへ転入','JRAから転出','JRAより転出','登録抹消') and not r[3],r
  totals=[int(t[1][4]) for t in p.tables if len(t)==2 and t[0][:4]==['1着','2着','3着','4着以下']];assert len(totals)==2 and sum(totals)+sum(r[7] in ('除外','取消') for r in rows)==len(rows),(totals,len(rows));items.append(meta);done.add(x['name'])
 except Exception as e:meta['validationError']=str(e);holds.append(meta);print('HOLD',x['name'],str(e)[:90],flush=True)
 (w/'fetches.json').write_text(json.dumps(items,ensure_ascii=False,indent=2));(w/'profile-fetch-holds.json').write_text(json.dumps(holds,ensure_ascii=False,indent=2));(w/'profile-requests.json').write_text(json.dumps(requestlog,ensure_ascii=False,indent=2))
 if len(requestlog)%10==0:print('profiles requested',len(requestlog),'complete',len(items),'of queue',len(queue),flush=True)
(w/'fetches.json').write_text(json.dumps(items,ensure_ascii=False,indent=2));(w/'profile-fetch-holds.json').write_text(json.dumps(holds,ensure_ascii=False,indent=2));(w/'profile-requests.json').write_text(json.dumps(requestlog,ensure_ascii=False,indent=2));print('PROFILE COMPLETE',len(items),'validated, holds',len(holds),flush=True)
