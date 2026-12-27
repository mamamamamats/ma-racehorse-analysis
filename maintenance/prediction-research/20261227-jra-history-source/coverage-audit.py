"""Identify suspected missing meeting days without asserting an official calendar."""
import pathlib,json,pandas as pd
p=pathlib.Path(__file__).resolve().parent
d=pd.read_csv(p/'normalized-runners.csv.gz',usecols=['race_id','date','venue'],dtype=str).drop_duplicates('race_id');d['meeting']=d.race_id.str[:8];d['day']=d.race_id.str[8:10].astype(int);missing=[]
for meeting,g in d.groupby('meeting'):
 for day in range(1,int(g.day.max())+1):
  if day not in set(g.day):missing.append({'meetingId':meeting,'venue':g.venue.iloc[0],'missingDayNumber':day,'status':'suspected; calendar/official result index confirmation required'})
(p/'suspected-meeting-day-gaps.json').write_text(json.dumps(missing,ensure_ascii=False,indent=2)+'\n')
