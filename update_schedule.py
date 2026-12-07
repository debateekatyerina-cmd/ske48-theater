import datetime as dt, json, re, time, os, unicodedata
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup
BASE='https://ske48.co.jp/'
MIN='2020-11-30'
path=Path('schedule.json')
data=json.loads(path.read_text()) if path.exists() else {}
session=requests.Session()
session.headers['User-Agent']='SKE48 personal schedule index (low frequency)'
def get(url):
    time.sleep(1.5)
    r=session.get(url,timeout=30);r.raise_for_status()
    return BeautifulSoup(r.content,'html.parser')
def parse(raw):
    raw=re.sub(r'^公演\s*','',raw).strip()
    tm=re.search(r'(\d{1,2})[:：](\d{2})\s*開演',raw)
    title=re.search(r'「([^」]+)」\s*公演',raw)
    team=re.search(r'チーム\s*(KⅡ|KII|K2|S|E)',raw)
    name=title[1] if title else re.sub(r'[＜<（(]?\s*\d{1,2}[:：]\d{2}\s*開演.*','',raw).strip()
    special=raw[title.end():tm.start()].strip(' ＜<（(　') if title and tm else ''
    return dict(title=name,team='Team '+team[1] if team else '',special=special,time=f'{int(tm[1]):02}:{tm[2]}' if tm else '',status='cancelled' if re.search('中止|休演',raw) else 'scheduled')
def detail_fields(detail, item):
    lines=[unicodedata.normalize('NFKC', x).strip() for x in detail.stripped_strings]
    if not item.get('time'):
        for line in lines:
            match=re.search(r'(?<!\d)([01]?\d|2[0-3]):([0-5]\d)\s*開演',line)
            if match:
                item['time']=f'{int(match[1]):02}:{match[2]}';break
    for i,line in enumerate(lines):
        match=re.match(r'^\s*[【〖〔\[〈《(]?\s*(?:出演\s*)?メンバー\s*[】〗〕\]〉》)]?\s*[:：]?\s*(.*)$',line)
        if not match: continue
        names=match[1].strip() or (lines[i+1] if i+1<len(lines) else '')
        if not names or re.match(r'^[■●※【〖]',names): continue
        members=[x.strip() for x in re.split(r'[・、,，]',names) if x.strip()]
        if members and all(1<=len(x)<=30 for x in members):
            item['members']=members;break

def month(y,m):
    soup=get(f'{BASE}schedule/list/{y}/{m}/')
    result={}
    for a in soup.select('a[href*="/schedule/detail/"]'):
        raw=' '.join(a.stripped_strings)
        if not re.match(r'^公演\s',raw): continue
        day=None
        for p in a.parents:
            if p.name in ('body','html'): break
            txt=' '.join(p.stripped_strings)
            match=re.match(r'^(\d{1,2})\s*(MON|TUE|WED|THU|FRI|SAT|SUN)\b',txt)
            if match: day=int(match[1]);break
        if not day: raise ValueError('Day not found: '+raw)
        date=dt.date(y,m,day).isoformat()
        if date<MIN: continue
        item=parse(raw);item['source']=urljoin(BASE,a['href'])
        previous=next((x for x in data.get(date,[]) if x.get('source')==item['source']),{})
        if previous.get('members') and previous.get('time') and date<today.isoformat() and not recent and not target:
            item['members']=previous['members']
            item['time']=item['time'] or previous['time']
        else:
            try:
                detail_fields(get(item['source']),item)
            except requests.RequestException as e: print('Detail unavailable',e)
            if not item.get('members') and previous.get('members'): item['members']=previous['members']
            if not item.get('time') and previous.get('time'): item['time']=previous['time']
        result.setdefault(date,[]).append(item)
    if not result: raise ValueError('No performances parsed; retaining previous month')
    for date,rows in result.items(): data[date]=rows
    print(y,m,sum(map(len,result.values())),flush=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
today=dt.datetime.now(ZoneInfo('Asia/Tokyo')).date()
current=today.year*12+today.month-1
start=2020*12+10 if os.getenv('HISTORY','').lower()=='true' else current-1
target=os.getenv("TARGET_MONTH", "").strip()
if target:
    y,m=map(int,target.split("-"))
    dt.date(y,m,1)
    months=[y*12+m-1]
else:
    months=range(start,current+2)
success=0
for n in months:
    y,m=divmod(n,12);m+=1;recent=n>=current-1
    try: month(y,m);success+=1
    except (requests.RequestException,ValueError) as e: print('Skipped',y,m,e,flush=True)
if not success: raise SystemExit('No months updated')
