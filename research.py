import os, csv, json, re, datetime as dt, urllib.parse as u, urllib.robotparser as rp, time
from collections import Counter
import requests
from bs4 import BeautifulSoup
from dateutil.parser import isoparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'research_results'; OUT.mkdir(exist_ok=True)
TODAY=dt.date.today(); END=TODAY+dt.timedelta(days=365)
UA='EventIntelligenceResearch/0.5'; session=requests.Session(); session.headers['User-Agent']=UA
logs=[]; robots={}; seen=set(); results=[]
VERSION='0.5'; COMMIT=os.getenv('GITHUB_SHA','local')
def read(name):
 with (ROOT/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name, rows, fields):
 with (OUT/name).open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def fetch(url, depth=0, xml=False):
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
 if r.is_redirect:return fetch(u.urljoin(url,r.headers['Location']),depth+1,xml)
 r.raise_for_status()
 if xml:return r.text
 soup=BeautifulSoup(r.text,'html.parser');soup.final_url=url;return soup
def nodes(x):
 if isinstance(x,dict):
  if any(str(t).endswith('Event') for t in ([x.get('@type')] if isinstance(x.get('@type'),str) else x.get('@type',[]) or [])):yield x
  for v in x.values():yield from nodes(v)
 elif isinstance(x,list):
  for v in x:yield from nodes(v)
def clean(x):return BeautifulSoup(str(x or ''),'html.parser').get_text(' ',strip=True)
def keywords(title,desc):
 stop=set('showcases showcase partnership partnerships cutting-edge future industry programme participants digital catapult join about after before their there which where event events conference annual summit this that with from will have your more into through including between other also join learn information register registration online world international'.split())
 words=re.findall(r'\b[A-Za-z][A-Za-z-]{3,}\b',title+' '+title+' '+desc)
 c=Counter(w.lower() for w in words if w.lower() not in stop);return '; '.join(w.title() for w,n in c.most_common(6))
def norm(s):return re.sub(r'\W+','',s.lower())
def urlkey(s):
 p=u.urlsplit(s);return (p.netloc.lower(),p.path.rstrip('/'))
existing=[]; fields=[]; known=set(); titles=set()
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
   desc=clean(e.get('description')); org=e.get('organizer');org=org if isinstance(org,dict) else {}; row=dict.fromkeys(fields,'');row.update({'Title/Name':title,'Delivered by/ Main Sponsor':clean(org.get('name')),'Start Date':date,'End Date':end,'Event Description':desc,'Country':country,'City':addr.get('addressLocality',''),'Event URL':url,'Suggested Keywords':keywords(title,desc),'Research Source':page,'Review Status':'Unverified candidate'});results.append(row);seen.add(key)
def links(soup,page):
 found={}
 for a in soup.find_all('a',href=True):
  base=soup.find('base',href=True); base_url=u.urljoin(page,base['href']) if base else page
  url=u.urljoin(base_url,a['href']).split('#')[0];p=u.urlsplit(url)
  if p.scheme not in ('http','https') or p.netloc!=u.urlsplit(page).netloc or url==page:continue
  text=(a.get_text(' ',strip=True)+' '+p.path).lower()
  if re.search(r'sponsorship|gallery|privacy|login|contact|register|ticket|exhibitor|past-events|event-wrap|post-event-report|\.(pdf|jpg|png)$',text):continue
  score=3 if re.search(r'/(events?|conferences?|webinars?)/[^/]+',p.path) else 2 if re.search(r'events?|conferences?|webinars?|what.s.on',text) else 1 if re.search(r'newsroom|news',text) else 0
  if score:found[url]=score
 return sorted(found,key=lambda x:-found[x])[:12]
MONTH=r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
DATE=re.compile(r'\b(\d{1,2})(?:st|nd|rd|th)?(?:\s*[-–—]\s*(\d{1,2}))?\s+('+MONTH+r')\s+(20\d{2})\b',re.I)
def date_pairs(scope):
 text=scope.get_text(' ',strip=True)
 dates=[]
 for t in scope.find_all('time',datetime=True):
  try:
   d=isoparse(t['datetime']).date()
   if TODAY<=d<=END:dates.append((d,None))
  except (ValueError,TypeError):pass
 for m in DATE.finditer(text[:12000]):
  try:
   from dateutil.parser import parse
   start=parse(f'{m[1]} {m[3]} {m[4]}').date(); end=parse(f'{m[2]} {m[3]} {m[4]}').date() if m[2] else None
   if TODAY<=start<=END and (not end or end>=start):dates.append((start,end))
  except ValueError:pass
 for m in re.finditer(r'\b('+MONTH+r')\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s*[-–—]\s*(\d{1,2}))?,?\s+(20\d{2})\b',text[:12000],re.I):
  try:
   from dateutil.parser import parse
   d=parse(f'{m[2]} {m[1]} {m[4]}').date(); e=parse(f'{m[3]} {m[1]} {m[4]}').date() if m[3] else None
   if TODAY<=d<=END and (not e or e>=d):dates.append((d,e))
  except ValueError:pass
 dates=list(set(dates)); dates=[(d,e) for d,e in dates if e or not any(a==d and b for a,b in dates)]
 return dates

def event_scope(soup):
 # Work on a copy: discovery still needs the original links.
 copy=BeautifulSoup(str(soup),'html.parser')
 for tag in copy.select('nav, aside, footer, script, style, [role="navigation"], .related-events, .related-posts, .upcoming-events, .event-sidebar, .sidebar, .recommendations'):
  tag.decompose()
 h=copy.find('h1')
 if not h:return None,None
 scope=h.find_parent('article') or h.find_parent('main') or copy.find('main') or copy
 # Prefer explicitly labelled date blocks near the main heading.
 return h,scope

def contextual_dates(h,scope):
 blocks=[]
 for tag in scope.find_all(True):
  if tag.name not in ('div','p','span','section','time','dd','li'):continue
  attrs=' '.join(tag.get('class',[]))+' '+str(tag.get('id',''))+' '+str(tag.get('itemprop',''))
  text=tag.get_text(' ',strip=True)
  if len(text)>350:continue
  if re.search(r'event[-_ ]?(date|time)|startDate|date[-_ ]?(display|range)|^date$',attrs,re.I) or re.match(r'^(event date|date|when)\s*:',text,re.I):
   blocks.extend(date_pairs(tag))
 def unique(ds):
  ds=set(ds);return sorted(((d,e) for d,e in ds if e or not any(a==d and b for a,b in ds)),key=lambda x:(x[0],x[1] or x[0]))
 preferred=unique(blocks)
 if preferred:return preferred,'labelled date block'
 # Stop before a related-events heading, even if the site has no useful CSS classes.
 for heading in scope.find_all(['h2','h3','h4']):
  if re.search(r'^(related|other|more|upcoming|similar) (events|posts|articles)',heading.get_text(' ',strip=True),re.I):
   for sibling in list(heading.next_siblings):
    if hasattr(sibling,'decompose'):sibling.decompose()
    else:sibling.extract()
   heading.decompose()
 return unique(date_pairs(scope)),'main event content'

def html_extract(soup,page,provider):
 h,scope=event_scope(soup); title=h.get_text(' ',strip=True) if h else ''
 if not title or re.fullmatch(r'events?|upcoming events|news|home|conferences|what.s on',title,re.I):return 'No specific event heading'
 if not re.search(r'event|conference|webinar|summit|airshow|exhibition|forum|workshop|lecture|symposium|showcase',page+' '+title,re.I):return 'No event-specific signal'
 text=scope.get_text(' ',strip=True)
 if re.search(r'\b(event cancelled|event canceled|event postponed)\b',text,re.I):return 'Cancellation/postponement signal'
 dates,evidence=contextual_dates(h,scope)
 if len(dates)!=1:return 'Ambiguous or missing date ('+evidence+'): '+str(dates)
 start,end=dates[0]; date=start.strftime('%d %B %Y');key=(norm(title),date)
 if urlkey(page) in known or key in titles or key in seen:return 'Possible duplicate'
 meta=soup.find('meta',attrs={'name':'description'});desc=meta.get('content','') if meta else ''
 row=dict.fromkeys(fields,'');row.update({'Title/Name':title,'Start Date':date,'End Date':end.strftime('%d %B %Y') if end else '', 'Event Description':desc,'Event URL':page,'Suggested Keywords':keywords(title,desc),'Research Source':page,'Review Status':'HTML candidate - verify '+evidence});results.append(row);seen.add(key);return 'HTML candidate extracted: '+evidence

def enrich(row):
 title=row['Title/Name']; desc=row['Event Description']; text=title+' '+desc
 rules=[('1. Exhibition',r'\b(exhibition|airshow|expo|trade show)\b'),('2. Conference',r'\b(conference|summit|symposium)\b'),('6. Lecture',r'\b(lecture|talk)\b'),('8. Training/Workshop',r'\b(workshop|training course)\b'),('7. Network',r'\bnetworking\b')]
 if not row['Event Category']:
  row['Event Category']=next((c for c,pattern in rules if re.search(pattern,title,re.I)),'')
 if not row['Delivery Type']:
  row['Delivery Type']='Hybrid' if re.search(r'\bhybrid event\b',text,re.I) else 'Virtual - Online' if re.search(r'\b(webinar|online event|virtual event)\b',text,re.I) else 'In Person' if re.search(r'\b(in.person event|in.person only|face.to.face event)\b',text,re.I) else ''
 # Only explicit location phrases; never infer from provider region.
 for city,country in [('London','United Kingdom'),('Dubai','United Arab Emirates'),('Manchester','United Kingdom'),('Birmingham','United Kingdom'),('Edinburgh','United Kingdom'),('Glasgow','United Kingdom'),('Bristol','United Kingdom'),('Cardiff','United Kingdom'),('Belfast','United Kingdom'),('Farnborough','United Kingdom'),('Paris','France'),('Munich','Germany'),('Frankfurt','Germany')]:
  if not row['City'] and re.search(r'\b(?:in|at)\s+(?:[^,.]{0,45}\s+in\s+)?'+city+r'\b',desc,re.I):
   row['City']=city; row['Country']=row['Country'] or country
 row['Confidence']='Medium' if row['Review Status'].startswith('HTML') else 'Higher (structured data)'
 row['Engine Version']=VERSION; row['Commit']=COMMIT
 row['Research Provider']=row.pop('_provider','')
 return row
def sitemap_links(home):
 origin=u.urlsplit(home); root=f'{origin.scheme}://{origin.netloc}'
 parser=robots.get(root); seeds=(parser.site_maps() or []) if parser else []
 queue=list(dict.fromkeys(seeds+[root+'/sitemap.xml'])); found=[]; visited=set()
 import xml.etree.ElementTree as ET
 while queue and len(visited)<3:
  url=queue.pop(0)
  if url in visited or u.urlsplit(url).netloc!=origin.netloc:continue
  visited.add(url)
  try:
   raw=fetch(url,xml=True)
   if len(raw)>5000000:continue
   tree=ET.fromstring(raw)
   locs=[x.text.strip() for x in tree.iter() if x.tag.split('}')[-1]=='loc' and x.text]
   if tree.tag.split('}')[-1]=='sitemapindex':
    queue.extend(sorted(locs,key=lambda x:not bool(re.search(r'event|conference',x,re.I))))
   else:
    found.extend(x for x in locs if u.urlsplit(x).netloc==origin.netloc and re.search(r'/(events?|conferences?|webinars?)/[^/]+',u.urlsplit(x).path,re.I))
   status='OK: sitemap'
  except Exception as exc:status=str(exc)
  logs.append({'Engine Version':VERSION,'Commit':COMMIT,'Provider':current_provider,'URL':url,'Status':status,'Candidates':0})
 return list(dict.fromkeys(found))[:6]

def run():
 global existing,fields,known,titles,current_provider
 existing=read('Database_with_Keywords.csv'); fields=list(existing[0]); known={urlkey(r['Event URL']) for r in existing if r['Event URL']}; titles={(norm(r['Title/Name']),r['Start Date']) for r in existing}
 providers=[r for r in read('Search By Tool.csv') if r['World Region'].strip()=='United Kingdom' and r['Home Page URL'].startswith('http')][:50]
 coverage=[]
 for r in providers:
  name=r['Search By']; current_provider=name; home=r['Home Page URL']; pages=[home]; first=len(logs); initial=len(results)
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
    if len(visited)==1:
     extra=sitemap_links(actual); pages[5:5]=[x for x in extra if x not in pages]
   except Exception as exc:status=str(exc)
   for row in results[before:]:row['_provider']=name
   logs.append({'Engine Version':VERSION,'Commit':COMMIT,'Provider':name,'URL':page,'Status':status,'Candidates':len(results)-before});print(name,page,status,flush=True)
  checks=logs[first:]; coverage.append({'Provider':name,'Homepage':home,'Checks':len(checks),'Successful checks':sum(x['Status'].startswith('OK:') for x in checks),'Candidates':len(results)-initial})
 write('provider_coverage.csv',coverage,['Provider','Homepage','Checks','Successful checks','Candidates'])
 write('candidate_events.csv',[enrich(r) for r in results],fields+['Research Source','Review Status','Confidence','Engine Version','Commit','Research Provider']);write('research_log.csv',logs,['Engine Version','Commit','Provider','URL','Status','Candidates']);print(f'{len(results)} candidates; master unchanged')

def self_test():
 global TODAY,END
 saved=(TODAY,END); TODAY=dt.date(2026,12,2); END=dt.date(2027,12,2)
 try:
  for html,expected in [
   ('<main><h1>Airshow</h1><div class="event-date">15–19 November 2027</div><aside>7 September 2027</aside><p>12 October 2027</p></main>',[(dt.date(2027,11,15),dt.date(2027,11,19))]),
   ('<main><h1>Showcase</h1><p>18 February 2027</p><h2>Related events</h2><p>20 March 2027</p></main>',[(dt.date(2027,2,18),None)]),
   ('<main><h1>Conference</h1><p>18 February 2027</p><p>20 March 2027</p></main>',[(dt.date(2027,2,18),None),(dt.date(2027,3,20),None)])]:
   h,scope=event_scope(BeautifulSoup(html,'html.parser')); actual,_=contextual_dates(h,scope); assert actual==expected,(actual,expected)
 finally:TODAY,END=saved
 print('V0.5 regression tests passed',flush=True)
if __name__=='__main__':
 self_test()
 import sys
 if '--self-test' not in sys.argv:run()
