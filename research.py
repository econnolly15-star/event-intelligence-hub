import csv, json, re, datetime as dt, urllib.parse as u, urllib.robotparser as rp, time
from collections import Counter
import requests
from bs4 import BeautifulSoup
from dateutil.parser import isoparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'research_results'; OUT.mkdir(exist_ok=True)
TODAY=dt.date.today(); END=TODAY+dt.timedelta(days=365)
UA='EventIntelligenceResearch/0.1'; session=requests.Session(); session.headers['User-Agent']=UA
logs=[]; robots={}; seen=set(); results=[]
def read(name):
 with (ROOT/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name, rows, fields):
 with (OUT/name).open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def fetch(url):
 p=u.urlsplit(url)
 if p.scheme not in ('http','https') or not p.hostname:raise ValueError('Invalid URL')
 origin=f'{p.scheme}://{p.netloc}'
 if origin not in robots:
  r=session.get(origin+'/robots.txt',timeout=12,allow_redirects=False)
  if r.status_code==404:robots[origin]=None
  elif r.status_code==200:
   parser=rp.RobotFileParser();parser.parse(r.text.splitlines());robots[origin]=parser
  else:raise ValueError('robots.txt unavailable: '+str(r.status_code))
 if robots[origin] and not robots[origin].can_fetch(UA,url):raise ValueError('robots.txt disallows URL')
 time.sleep(1)
 r=session.get(url,timeout=15,allow_redirects=False)
 if r.is_redirect:raise ValueError('Redirect: '+r.headers.get('Location',''))
 r.raise_for_status();return BeautifulSoup(r.text,'html.parser')
def nodes(x):
 if isinstance(x,dict):
  if any(str(t).endswith('Event') for t in ([x.get('@type')] if isinstance(x.get('@type'),str) else x.get('@type',[]) or [])):yield x
  for v in x.values():yield from nodes(v)
 elif isinstance(x,list):
  for v in x:yield from nodes(v)
def clean(x):return BeautifulSoup(str(x or ''),'html.parser').get_text(' ',strip=True)
def keywords(title,desc):
 stop=set('about after before their there which where event events conference annual summit this that with from will have your more into through including between other also join learn information register registration online world international'.split())
 words=re.findall(r'\b[A-Za-z][A-Za-z-]{3,}\b',title+' '+title+' '+desc)
 c=Counter(w.lower() for w in words if w.lower() not in stop);return '; '.join(w.title() for w,n in c.most_common(6))
def norm(s):return re.sub(r'\W+','',s.lower())
def urlkey(s):
 p=u.urlsplit(s);return (p.netloc.lower(),p.path.rstrip('/'))
existing=read('Database_with_Keywords.csv'); fields=list(existing[0]); known={urlkey(r['Event URL']) for r in existing if r['Event URL']}; titles={(norm(r['Title/Name']),r['Start Date']) for r in existing}
def extract(soup,page,provider):
 for tag in soup.find_all('script',type='application/ld+json'):
  try:data=json.loads(tag.string or tag.get_text())
  except (ValueError,TypeError):continue
  for e in nodes(data):
   try:start=isoparse(e['startDate']).date()
   except (KeyError,ValueError,TypeError):continue
   if not TODAY<=start<=END:continue
   if str(e.get('eventStatus','')).endswith(('EventCancelled','EventPostponed')):continue
   title=clean(e.get('name')); raw=e.get('url'); raw=raw if isinstance(raw,str) else ''
   if not raw:continue
   url=u.urljoin(page,raw); p=u.urlsplit(url)
   if p.scheme not in ('http','https') or not title:continue
   date=start.strftime('%d %B %Y'); key=(norm(title),date)
   if urlkey(url) in known or key in titles or key in seen:continue
   end=''
   try:end=isoparse(e['endDate']).date().strftime('%d %B %Y')
   except (KeyError,ValueError,TypeError):pass
   loc=e.get('location');loc=loc if isinstance(loc,dict) else {}; addr=loc.get('address');addr=addr if isinstance(addr,dict) else {}; country=addr.get('addressCountry','');country=country.get('name','') if isinstance(country,dict) else country
   desc=clean(e.get('description')); org=e.get('organizer');org=org if isinstance(org,dict) else {}; row=dict.fromkeys(fields,'');row.update({'Title/Name':title,'Delivered by/ Main Sponsor':clean(org.get('name') or provider),'Start Date':date,'End Date':end,'Event Description':desc,'Country':country,'City':addr.get('addressLocality',''),'Event URL':url,'Suggested Keywords':keywords(title,desc),'Research Source':page,'Review Status':'Unverified candidate'});results.append(row);seen.add(key)
def links(soup,page):
 found={}
 for a in soup.find_all('a',href=True):
  url=u.urljoin(page,a['href']).split('#')[0];p=u.urlsplit(url)
  if p.scheme not in ('http','https') or p.netloc!=u.urlsplit(page).netloc or url==page:continue
  text=(a.get_text(' ',strip=True)+' '+p.path).lower()
  score=2 if re.search(r'events?|conferences?|webinars?|what.s.on',text) else 1 if re.search(r'newsroom|news',text) else 0
  if score:found[url]=score
 return sorted(found,key=lambda x:-found[x])[:3]
providers=[r for r in read('Search By Tool.csv') if r['World Region'].strip()=='United Kingdom' and r['Home Page URL'].startswith('http')][:10]
for r in providers:
 name=r['Search By']; home=r['Home Page URL']; pages=[home]
 for page in pages:
  before=len(results)
  try:
   soup=fetch(page);extract(soup,page,name)
   if page==home:pages.extend(links(soup,page))
   status='OK'
  except Exception as exc:status=str(exc)
  logs.append({'Provider':name,'URL':page,'Status':status,'Candidates':len(results)-before});print(name,page,status,flush=True)
write('candidate_events.csv',results,fields+['Research Source','Review Status']);write('research_log.csv',logs,['Provider','URL','Status','Candidates']);print(f'{len(results)} candidates; master unchanged')
