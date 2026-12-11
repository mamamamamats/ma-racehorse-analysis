import sys,pathlib,json,subprocess,time,hashlib,gzip,re,datetime,email.utils
sys.path.insert(0,'/tmp/jra-html-libs')
from bs4 import BeautifulSoup
w=pathlib.Path(__file__).parent;rawdir=w/'cards';rawdir.mkdir(exist_ok=True)
initial='https://www.jra.go.jp/JRADB/accessD.html?CNAME=pw01dde0107202604031020261212/ED'
old=json.loads((w/'card-requests.json').read_text());cache={x['url']:x for x in old};nextkey=max(int(x['key'].split('-')[1]) for x in old);queue=[initial];seen=set();cards=[];results=[];n=0
while queue:
 url=queue.pop(0)
 if url in seen:continue
 seen.add(url);n+=1
 if url in cache:
  key=cache[url]['key'];raw=gzip.decompress((rawdir/(key+'.html.gz')).read_bytes());headers=gzip.decompress((rawdir/(key+'.headers.gz')).read_bytes());status=str(cache[url]['httpStatus'])
 else:
  nextkey+=1;key='card-%03d'%nextkey
  time.sleep(1.5)
  c=subprocess.run(['curl','--max-time','30','-sS','-D',str(rawdir/(key+'.headers')),'-o',str(rawdir/(key+'.html')),'-w','%{http_code}',url],capture_output=True,text=True)
  status=c.stdout;raw=(rawdir/(key+'.html')).read_bytes() if (rawdir/(key+'.html')).exists() else b'';headers=(rawdir/(key+'.headers')).read_bytes()
 (rawdir/(key+'.html.gz')).write_bytes(gzip.compress(raw,mtime=0));(rawdir/(key+'.headers.gz')).write_bytes(gzip.compress(headers,mtime=0));dates=[x.split(':',1)[1].strip() for x in headers.decode(errors='replace').splitlines() if x.lower().startswith('date:')];captured=email.utils.parsedate_to_datetime(dates[-1]).isoformat() if dates else datetime.datetime.now(datetime.timezone.utc).isoformat();meta={'key':key,'url':url,'httpStatus':int(status) if status.isdigit() else status,'capturedAt':captured,'htmlSha256':hashlib.sha256(raw).hexdigest()};results.append(meta)
 if status!='200':
  (w/'network-stop.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2));print('STOP',status,url,flush=True);break
 try:
  soup=BeautifulSoup(raw.decode('cp932',errors='strict'),'html.parser');heading=next(x.get_text(' ',strip=True) for x in soup.select('h1') if '出馬表' in x.get_text());m=re.search(r'(2026)年12月(12|13)日.*?(中山|阪神|中京).*?(\d+)レース',heading);assert m,heading;date='2026/12/'+m[2];venue=m[3];rn=int(m[4]);runners=[]
  for tr in soup.select('table')[0].select('tbody tr'):
   links=[a for a in tr.select('td.horse a[href]') if '/JRADB/accessU.html?' in a.get('href','')]
   if not links:continue
   assert len(links)==1;num=tr.select_one('td.num').get_text(strip=True);assert not num or num.isdigit() or num in ('取消','除外');runners.append({'name':links[0].get_text(' ',strip=True),'num':int(num) if num.isdigit() else None,'entryStatus':'withdrawn' if num in ('取消','除外') else 'entered','numberText':num,'officialUrl':'https://www.jra.go.jp'+links[0]['href']})
  assert runners and len({r['name'] for r in runners})==len(runners);assert not all(r['num'] for r in runners) or len({r['num'] for r in runners})==len(runners)
  names=[h.get_text(' ',strip=True) for h in soup.select('h2')];card={'date':date,'venue':venue,'r':rn,'heading':heading,'headings':names,'horses':runners,'numbersAssigned':all(r['num'] is not None for r in runners if r['entryStatus']=='entered'),'source':meta};cards.append(card)
  for a in soup.select('a[href]'):
   href=a.get('href','')
   if href.startswith('/JRADB/accessD.html?') and re.search(r'2026121[23]/',href):
    nxt='https://www.jra.go.jp'+href
    if nxt not in seen and nxt not in queue:queue.append(nxt)
 except Exception as e:meta['parseError']=str(e);print('PARSE HOLD',key,str(e),flush=True)
 (w/'official-cards.json').write_text(json.dumps(cards,ensure_ascii=False,indent=2));(w/'card-requests.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
 if n%6==0:print('saved',n,'cards; queue',len(queue),flush=True)
(w/'official-cards.json').write_text(json.dumps(cards,ensure_ascii=False,indent=2));(w/'card-requests.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print('COMPLETE',len(cards),'cards',len({h['name'] for c in cards for h in c['horses']}),'unique horses',flush=True)
