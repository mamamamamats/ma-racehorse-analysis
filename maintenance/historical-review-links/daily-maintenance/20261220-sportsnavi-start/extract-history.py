"""Extract raw Sportsnavi table cells offline; never claims history completeness."""
import argparse,gzip,json,re
from html.parser import HTMLParser
class Tables(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.tables=[];self.table=None;self.row=None;self.cell=None
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='table':self.table=[]
  elif self.table is not None:
   if tag=='tr':self.row=[]
   elif tag in ('td','th'):self.cell={'text':'','links':[]}
   elif tag=='a' and self.cell is not None and a.get('href'):self.cell['links'].append(a['href'])
 def handle_data(self,data):
  if self.cell is not None:self.cell['text']+=data
 def handle_endtag(self,tag):
  if tag in ('td','th') and self.cell is not None:
   self.cell['text']=re.sub(r'\s+',' ',self.cell['text']).strip()
   if self.row is not None:self.row.append(self.cell)
   self.cell=None
  elif tag=='tr' and self.row is not None:
   if self.table is not None:self.table.append(self.row)
   self.row=None
  elif tag=='table' and self.table is not None:self.tables.append(self.table);self.table=None
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--html',required=True);p.add_argument('--horse-name',required=True);p.add_argument('--out',required=True);a=p.parse_args();raw=gzip.open(a.html,'rb').read();s=raw.decode('utf8',errors='strict');title=re.search(r'<title[^>]*>(.*?)</title>',s,re.S).group(1);assert title=='競馬 - '+a.horse_name+' データベース - スポーツナビ','Horse identity/title mismatch';v=Tables();v.feed(s);matches=[t for t in v.tables if t and [x['text'] for x in t[0]][:3]==['日付','レース','着順']];assert len(matches)==1,'Missing/ambiguous history table';t=matches[0];n=len(t[0]);assert all(len(row)==n for row in t),'Column mismatch';d={'source':'sportsnavi','horseName':a.horse_name,'title':title,'complete':False,'status':'raw-extracted-requires-coverage-and-result-check','headers':t[0],'rows':t[1:],'rowCount':len(t)-1};open(a.out,'w').write(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'horse':a.horse_name,'rows':len(t)-1,'complete':False},ensure_ascii=False))
