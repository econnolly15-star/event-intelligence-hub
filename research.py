import csv, json, re, datetime as dt, urllib.parse as u, urllib.robotparser as rp, time
from collections import Counter
import requests
from bs4 import BeautifulSoup
from dateutil.parser import isoparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'research_results'; OUT.mkdir(exist_ok=True)
TODAY=dt.date.today(); END=TODAY+dt.timedelta(days=365)
UA='EventIntelligenceResearch/0.2'; session=requests.Session(); session.headers['User-Agent']=UA
logs=[]; robots={}; seen=set(); results=[]
def read(name):
 with (ROOT/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name, rows, fields):
 with (OUT/name).open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def fetch(url, depth=0):
 if depth>5:raise ValueError("Too many redirects")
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
 if r.is_redirect:return fetch(u.urljoin(url,r.headers['Location']),depth+1)
 r.raise_for_status();soup=BeautifulSoup(r.text,'html.parser');soup.final_url=url;return soup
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
   if not raw:
    if len(list(nodes(data)))!=1:continue
    raw=page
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
  if re.search(r'sponsor|gallery|privacy|login|contact|register|ticket|exhibit|past-events|\.(pdf|jpg|png)$',text):continue
  score=3 if re.search(r'/(events?|conferences?|webinars?)/[^/]+',p.path) else 2 if re.search(r'events?|conferences?|webinars?|what.s.on',text) else 1 if re.search(r'newsroom|news',text) else 0
  if score:found[url]=score
 return sorted(found,key=lambda x:-found[x])[:12]
MONTH=r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
DATE=re.compile(r'\b(\d{1,2})(?:st|nd|rd|th)?(?:\s*[-–—]\s*(\d{1,2}))?\s+('+MONTH+r')\s+(20\d{2})\b',re.I)
def html_extract(soup,page,provider):
 h=soup.find('h1'); title=clean(h.get_text(' ',strip=True)) if h else ''
 if not title or re.fullmatch(r'events?|upcoming events|news|home|conferences|what.s on',title,re.I):return 'No specific event heading'
 if not re.search(r'event|conference|webinar|summit|airshow|exhibition|forum|workshop|lecture|symposium',page+' '+title,re.I):return 'No event-specific signal'
 main=soup.find('main') or soup.find('article') or soup
 text=main.get_text(' ',strip=True)
 if re.search(r'\b(event cancelled|event canceled|event postponed)\b',text,re.I):return 'Cancellation/postponement signal'
 dates=[]
 for m in DATE.finditer(text[:12000]):
  try:
   from dateutil.parser import parse
   start=parse(f'{m[1]} {m[3]} {m[4]}').date(); end=parse(f'{m[2]} {m[3]} {m[4]}').date() if m[2] else None
   if TODAY<=start<=END and (not end or end>=start):dates.append((start,end))
  except ValueError:pass
 if len(set(dates))!=1:return 'No unique explicit future date/range'
 start,end=dates[0]; date=start.strftime('%d %B %Y');key=(norm(title),date)
 if urlkey(page) in known or key in titles or key in seen:return 'Possible duplicate'
 meta=soup.find('meta',attrs={'name':'description'});desc=meta.get('content','') if meta else ''
 row=dict.fromkeys(fields,'');row.update({'Title/Name':title,'Delivered by/ Main Sponsor':provider,'Start Date':date,'End Date':end.strftime('%d %B %Y') if end else '', 'Event Description':desc,'Event URL':page,'Suggested Keywords':keywords(title,desc),'Research Source':page,'Review Status':'HTML candidate - manual date and event verification required'});results.append(row);seen.add(key);return 'HTML candidate extracted'
providers=[r for r in read('Search By Tool.csv') if r['World Region'].strip()=='United Kingdom' and r['Home Page URL'].startswith('http')][:10]
for r in providers:
 name=r['Search By']; home=r['Home Page URL']; pages=[home]
 visited=set()
 for page in pages:
  if len(visited)>=16:break
  if page in visited:continue
  visited.add(page)
  before=len(results)
  try:
   soup=fetch(page);actual=soup.final_url;extract(soup,actual,name)
   status='OK: structured candidate' if len(results)>before else 'OK: '+html_extract(soup,actual,name)
   if len(visited)<=4:
    pages.extend(x for x in links(soup,actual) if x not in pages)
  except Exception as exc:status=str(exc)
  logs.append({'Provider':name,'URL':page,'Status':status,'Candidates':len(results)-before});print(name,page,status,flush=True)
write('candidate_events.csv',results,fields+['Research Source','Review Status']);write('research_log.csv',logs,['Provider','URL','Status','Candidates']);print(f'{len(results)} candidates; master unchanged')
