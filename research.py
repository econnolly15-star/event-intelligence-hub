import os, csv, json, re, datetime as dt, urllib.parse as u, urllib.robotparser as rp, time
from collections import Counter
from difflib import SequenceMatcher
import hashlib
import requests
from bs4 import BeautifulSoup
from dateutil.parser import isoparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'research_results'; OUT.mkdir(exist_ok=True)
TODAY=dt.date.today(); END=TODAY+dt.timedelta(days=365)
UA='EventIntelligenceResearch/0.12'; session=requests.Session(); session.headers['User-Agent']=UA
logs=[]; robots={}; seen=set(); results=[]; rejected=[]; accepted_keys=set(); accepted_urls=set(); page_cache={}
VERSION='0.12'; COMMIT=os.getenv('GITHUB_SHA','local')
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
   # Deduplication follows validation, so invalid records cannot suppress valid ones.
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
 # Deduplication follows validation.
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
 row['Confidence']='Pending validation'
 row['Engine Version']=VERSION; row['Commit']=COMMIT
 row['Research Provider']=row.pop('_provider',row.get('Research Provider',''))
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


RELEVANT = re.compile(r"\b(defen[cs]e|military|armed forces|armou?red vehicles?|artillery|survivability|DSEI|ISAM|munitions|combat|military logistics|warfare|war studies|security|cyber\w*|aerospace|aviation|airshow|space|satellite|quantum|artificial intelligence|AI|robotics|autonomous|engineering|technology|innovation|intelligence|geopolitic\w*|statecraft|strategic|conflict|deterrence|nuclear|maritime|naval|missile|radar|semiconductor\w*|energy|STEM|manufacturing)\b",re.I)
EXCLUDE = re.compile(r"\b(UCAS|open day|university applications?|applying to university|PhD proposal|funding masterclass|student recruitment|del Pezzo|planetary formation|feminism today|musical theatre|fishing show|food exhibition|tribute concert)\b",re.I)
GENERIC = re.compile(r"^(home|news|events?|upcoming events|all events|what.s on|LSE events|King.s College London|events for .+|calendar|event listing)$",re.I)
def date_key(value):
 from dateutil.parser import parse
 try:return (isoparse(value) if re.match(r"^\d{4}-\d{2}-\d{2}",value or "") else parse(value,dayfirst=True)).date().isoformat()
 except (ValueError,TypeError,OverflowError):return ''
def identity(row):return (norm(row['Title/Name']),date_key(row['Start Date']))
def canonical(url):
 p=u.urlsplit(url);return (p.hostname.lower().removeprefix('www.') if p.hostname else '',re.sub('/+','/',p.path).rstrip('/'),tuple(sorted((k,v) for k,v in u.parse_qsl(p.query) if not k.startswith('utm_') and k not in ('fbclid','gclid'))))
def generic_url(url):
 p=u.urlsplit(url); path=p.path.strip('/').lower()
 return (not path and not p.query) or bool(re.search(r'//',p.path)) or (not p.query and path.split('/')[-1] in ('events','event','news','calendar','whats-on','upcoming-events','conferences'))
def title_matches(a,b):
 x,y=norm(a),norm(b)
 if not x or not y:return False
 if x==y or (min(len(x),len(y))>=4 and (x in y or y in x)):return True
 def acronym(t):return ''.join(w[0] for w in re.findall(r'[A-Za-z]+',t) if w.lower() not in ('and','of','the','for')) .lower()
 return (len(x)>=3 and x==acronym(b)) or (len(y)>=3 and y==acronym(a)) or similar_event(a,b)
def structured_events(soup):
 for tag in soup.find_all('script',type='application/ld+json'):
  try: yield from nodes(json.loads(tag.string or tag.get_text()))
  except (ValueError,TypeError): continue

def event_tokens(title):
 return set(re.findall(r'[a-z0-9]+',title.lower().replace('&',' and ')))-{'the','official','uk','government','global','event','and'}

def similar_event(a,b):
 x,y=event_tokens(a),event_tokens(b)
 return bool(x and y and (x==y or (len(x&y)>=2 and len(x&y)/len(x|y)>=0.8)))

def monitor(r,soup,actual):
 name=r['Title/Name']; old=date_key(r['Start Date']); output=[]
 for e in structured_events(soup):
  title=clean(e.get('name')); start=date_key(e.get('startDate')); status=str(e.get('eventStatus','')).split('/')[-1]
  if not (title_matches(title,name) or similar_event(title,name)):continue
  loc=e.get('location'); addr=loc.get('address',{}) if isinstance(loc,dict) else {}; addr=addr if isinstance(addr,dict) else {}
  city=clean(addr.get('addressLocality')); end=date_key(e.get('endDate')); oldend=date_key(r.get('End Date'))
  changed=(start and start!=old) or (end and end!=oldend) or (city and city.casefold()!=r.get('City','').casefold()) or status in ('EventCancelled','EventPostponed','EventRescheduled')
  if changed:
   decision='Needs review: possible new edition' if start and old and start[:4]!=old[:4] else 'Needs review: possible existing event change'
   output.append({'Event ID':r['Event ID'],'Title':name,'Old date':r['Start Date'],'Observed date':start,'Observed status':status,'Evidence URL':actual,'Decision':decision,'Observed end date':end,'Observed city':city,'Evidence type':'Matching structured event'})
 if not output:
  h,scope=event_scope(soup)
  if h and title_matches(name,h.get_text(' ',strip=True)):
   text=scope.get_text(' ',strip=True)[:1500]
   m=re.search(r'\b(?:this event (?:has been|is) |event )(cancelled|canceled|postponed|rescheduled)\b',text,re.I)
   if m:output.append({'Event ID':r['Event ID'],'Title':name,'Old date':r['Start Date'],'Observed date':'','Observed status':m[1],'Evidence URL':actual,'Decision':'Needs review: status signal','Observed end date':'','Observed city':'','Evidence type':'Matching heading and status text'})
 return output

THRESHOLD=75
STRONG=re.compile(r"\b(defen[cs]e|military|armou?red|artillery|survivability|DSEI|ISAM|cyber\w*|aerospace|aviation|airshow|satellite|quantum|robotics|naval|missile|geopolitic\w*|security|artificial intelligence|AI|conflict|deterrence|advanced manufacturing)\b",re.I)
def validate(row,soup):
 title=row['Title/Name']; url=row['Event URL']; desc=row['Event Description']; score=[0]*5
 def finish(reason):
  row['Validation Score']=sum(score);row['Score Breakdown']='/'.join(map(str,score));return reason
 if not title.strip() or GENERIC.fullmatch(title.strip()):return finish('Generic or missing title')
 if EXCLUDE.search(title) or re.search(r'\b(concert|musical|tribute band|food festival|fancyfaire|world travel market|specialty food|lord of the rings)\b',title,re.I):return finish('Excluded topic')
 if not soup:return finish('Destination unavailable')
 h,scope=event_scope(soup); heading=h.get_text(' ',strip=True) if h else ''
 text=scope.get_text(' ',strip=True)[:6000] if scope else ''
 combined=title+' '+desc
 score[0]=30 if STRONG.search(title+' '+desc) else 24 if RELEVANT.search(title+' '+desc) else 0
 start=date_key(row['Start Date']); matched=[e for e in structured_events(soup) if title_matches(title,clean(e.get('name')))]
 matching=[e for e in matched if date_key(e.get('startDate'))==start]
 dates,evidence=contextual_dates(h,scope) if h and scope else ([], '')
 heading_match=title_matches(title,heading)
 visible=heading_match and len(dates)==1 and dates[0][0].isoformat()==start
 score[1]=25 if matching or (visible and evidence=='labelled date block') else 20 if visible else 0
 event_signal=bool(re.search(r'\b(event|conference|exhibition|expo|summit|webinar|forum|workshop|lecture|symposium|showcase|airshow|register|registration|tickets|attend)\b',title+' '+text[:2500],re.I))
 score[2]=20 if matching else 18 if heading_match and event_signal else 0
 score[3]=10 if canonical(url)==canonical(row['Research Source']) else 8 # reachable source, authority not independently established
 score[4]=10 if heading_match or matching else 0
 if not start or not score[1]:return finish('Date lacks event-specific evidence')
 if matched and any(date_key(e.get('startDate')) not in ('',start) for e in matched):return finish('Destination date conflict')
 if matching and evidence=='labelled date block' and dates and start not in {d.isoformat() for d,e in dates}:return finish('Destination date conflict')
 if score[0]<15:return finish('Insufficient event-specific relevance')
 if not score[2] or not score[4]:return finish('Event identity or authenticity uncertain')
 if generic_url(url) and (u.urlsplit(url).path.strip('/') or not matching):return finish('Generic or malformed event URL')
 if any(str(e.get('eventStatus','')).endswith(('EventCancelled','EventPostponed')) for e in matching):return finish('Cancelled or postponed event; review')
 if row['End Date'] and date_key(row['End Date'])<start:return finish('End date precedes start date')
 if identity(row) in accepted_keys:return finish('Duplicate title/date')
 for prior in existing+results:
  old=date_key(prior['Start Date'])
  if old and abs((dt.date.fromisoformat(old)-dt.date.fromisoformat(start)).days)<=7 and (similar_event(title,prior['Title/Name']) or canonical(url)==canonical(prior['Event URL'])):return finish('Possible cross-source duplicate or date conflict')
 return finish('' if sum(score)>=THRESHOLD else 'Score below 75; review')
def validate_batch(rows,soup,actual):
 for row in rows:
  row=enrich(row); url=row['Event URL']; reason=''
  try:
   target=soup if canonical(url)==canonical(actual) else fetch(url)
   row['Event URL']=target.final_url
   reason=validate(row,target)
   if not reason:
    h,scope=event_scope(target)
    if scope and not row['Event Description']:
     row['Event Description']=next((p.get_text(' ',strip=True) for p in scope.find_all('p') if len(p.get_text(' ',strip=True))>80),'')[:600]
    for e in structured_events(target):
     if not title_matches(row['Title/Name'],clean(e.get('name'))):continue
     org=e.get('organizer'); loc=e.get('location')
     if isinstance(org,dict) and not row['Delivered by/ Main Sponsor']:row['Delivered by/ Main Sponsor']=clean(org.get('name'))
     if isinstance(loc,dict):
      addr=loc.get('address');addr=addr if isinstance(addr,dict) else {}
      row['City']=row['City'] or clean(addr.get('addressLocality'))
      country=addr.get('addressCountry');row['Country']=row['Country'] or clean(country.get('name') if isinstance(country,dict) else country)
      if str(loc.get('@type','')).endswith('VirtualLocation'):row['Delivery Type']='Virtual - Online'
    row['Suggested Keywords']=keywords(row['Title/Name'],row['Event Description']);row['_provider']=row['Research Provider'];row=enrich(row)
  except Exception as exc:
   reason='Destination verification failed: '+str(exc);row.setdefault('Validation Score',0);row.setdefault('Score Breakdown','0/0/0/0/0')
  row['Validation Reason']=reason or 'Weighted score and mandatory checks passed'
  row['Confidence']='Unverified' if reason else 'Validated signals (not independently verified)'
  if reason:rejected.append(row)
  else:
   accepted_keys.add(identity(row));accepted_urls.add(canonical(row['Event URL']));results.append(row)

def is_uk(value):
 return value.strip().lower() in {'united kingdom','uk','england','scotland','wales','northern ireland','great britain'}

def select(rows, region, url, uk_count, other_count):
 eligible=[r for r in rows if r.get(url,'').startswith(('http://','https://'))]
 uk=[r for r in eligible if is_uk(r.get(region,''))]; other=[r for r in eligible if not is_uk(r.get(region,''))]
 chosen=uk[:uk_count]+other[:other_count]
 return chosen+[r for r in eligible if r not in chosen][:max(0,uk_count+other_count-len(chosen))]

def stage(master_names, results, updates, orgs, places):
 staged=OUT/'staged'; staged.mkdir(exist_ok=True)
 changes=[]; rows=read(master_names[0]); assert len({r['Event ID'] for r in rows})==len(rows), 'Duplicate master Event IDs'; used={r['Event ID'] for r in rows}; seq=max([int(x[4:]) for x in used if re.fullmatch(r'EVT-\d+',x)]+[0]); keys={identity(r) for r in rows}
 date_counts=Counter((r.get('Research Provider'),date_key(r['Start Date'])) for r in results)
 for r in results:
  if date_counts[(r.get('Research Provider'),date_key(r['Start Date']))]>=3:
   changes.append({'Database':master_names[0],'Action':'Held: repeated date cluster','Record':'','Name':r['Title/Name'],'Evidence':r['Event URL']});continue
  if identity(r) in keys or int(r['Validation Score'])<75 or int(r['Score Breakdown'].split('/')[0])<15:continue
  seq+=1; new={k:r.get(k,'') for k in fields}; new['Event ID']=f'EVT-{seq:04d}'; new['Date Added']=TODAY.strftime('%d %B %Y'); rows.append(new); keys.add(identity(new)); changes.append({'Database':master_names[0],'Action':'Proposed addition','Record':new['Event ID'],'Name':new['Title/Name'],'Evidence':new['Event URL']})
 for name,records in [(master_names[0],rows),(master_names[1],read(master_names[1])),(master_names[2],read(master_names[2]))]:
  original=read(name); assert records[:len(original)]==original
  with (staged/name).open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(original[0]));w.writeheader();w.writerows(records)
 for r in updates:changes.append({'Database':master_names[0],'Action':'Held for review','Record':r['Event ID'],'Name':r['Title'],'Evidence':r['Evidence URL']})
 for name,items in [(master_names[1],orgs),(master_names[2],places)]:
  for r in items:changes.append({'Database':name,'Action':'Held for verification','Record':'','Name':r['Name'],'Evidence':r['Evidence URL']})
 write('change_report.csv',changes,['Database','Action','Record','Name','Evidence'])
 return len(rows)-len(read(master_names[0]))

def plan_jobs(existing,providers,venues,full=True):
 jobs=[]
 for kind,rows,region,url,name,uk,other in [('Database',existing,'Country','Event URL','Title/Name',15,5),('Provider',providers,'World Region','Home Page URL','Search By',40,10),('Venue',venues,'Country','Home Page URL','Name',12,3)]:
  jobs.extend((kind,r,region,url,name) for r in (rows if full else select(rows,region,url,uk,other)))
 return sorted(jobs,key=lambda j:not is_uk(j[1].get(j[2],'')))

def batch_plan():
 jobs=plan_jobs(read('Database_with_Keywords.csv'),read('Search By Tool.csv'),read('Search By Venue.csv'))
 uk=sum(is_uk(j[1].get(j[2],'')) for j in jobs)
 def ranges(a,b):return [{'start':i,'count':min(25,b-i)} for i in range(a,b,25)]
 return {'uk':ranges(0,uk),'other':ranges(uk,len(jobs)),'total':len(jobs)}

def run():
 master_names=['Database_with_Keywords.csv','Search By Tool.csv','Search By Venue.csv']
 hashes={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in master_names}
 global existing,fields,current_provider
 existing=read('Database_with_Keywords.csv'); fields=list(existing[0]); providers=read('Search By Tool.csv'); venues=read('Search By Venue.csv')
 accepted_keys.update(identity(r) for r in existing)
 jobs=plan_jobs(existing,providers,venues,os.getenv('RESEARCH_SCOPE')=='full')
 total_jobs=len(jobs); offset=int(os.getenv('BATCH_START','0')); count=int(os.getenv('BATCH_COUNT',str(total_jobs)))
 jobs=jobs[offset:offset+count]
 coverage=[]; updates=[]; orgs=[]; places=[]; observations=[]
 for kind,r,region,urlcol,namecol in jobs:
  name=r[namecol]; current_provider=name; home=r[urlcol]; pages=[home]; first=len(logs); initial=len(results); ri=len(rejected); visited=set(); limit=3 if kind=='Database' else 16
  for page in pages:
   if len(visited)>=limit:break
   if page in visited:continue
   visited.add(page); before=len(results); soup=None; actual=page
   try:
    soup=fetch(page);actual=soup.final_url;extract(soup,actual,name)
    if kind=='Database':updates.extend(monitor(r,soup,actual))
    status='OK: structured candidate' if len(results)>before else 'OK: '+html_extract(soup,actual,name)
    if kind!='Database' and len(visited)<=6:
     next_pages=[u.urljoin(actual,a['href']) for a in soup.select('a[rel~=next][href], a.pagination-next[href], a.next[href]') if u.urlsplit(u.urljoin(actual,a['href'])).netloc==u.urlsplit(actual).netloc]
     pages.extend(x for x in next_pages+links(soup,actual) if x not in pages)
    if kind!='Database' and len(visited)==1:pages[4:4]=[x for x in sitemap_links(actual) if x not in pages]
    for tag in soup.find_all('script',type='application/ld+json'):
     try: events=list(nodes(json.loads(tag.string or tag.get_text())))
     except (ValueError,TypeError):continue
     for e in events:
      title=clean(e.get('name')); start=date_key(e.get('startDate')); event_status=str(e.get('eventStatus',''))
      # Existing-event monitoring is handled once per page.
      if not start or not TODAY.isoformat()<=start<=END.isoformat() or not RELEVANT.search(title+' '+clean(e.get('description'))):continue
      for key,target,known_rows,known_col in [('organizer',orgs,providers,'Search By'),('sponsor',orgs,providers,'Search By'),('location',places,venues,'Name')]:
       values=e.get(key,[]); values=values if isinstance(values,list) else [values]
       for v in values:
        if not isinstance(v,dict) or not v.get('name'):continue
        n=clean(v['name']);
        if key=='location' and (str(v.get('@type','')).endswith('VirtualLocation') or re.search(r'^(online|virtual|zoom|teams|webinar)$|\b(room|suite)\b',n,re.I)):continue
        raw=v.get('url',''); link=u.urljoin(actual,raw) if isinstance(raw,str) and raw else ''
        if norm(n) not in {norm(x[known_col]) for x in known_rows} and not any(norm(x['Name'])==norm(n) for x in target):target.append({'Name':n,'Suggested URL':link,'Evidence URL':actual,'Event':title,'Decision':'Needs review - website and identity not verified'})
   except Exception as exc:status=str(exc)
   batch=results[before:];del results[before:]
   for row in batch:row['_provider']=name
   validate_batch(batch,soup,actual)
   for row in results[before:]+rejected[ri:]:row.setdefault('Source Type',kind)
   logs.append({'Engine Version':VERSION,'Commit':COMMIT,'Provider':name,'URL':page,'Status':status,'Candidates':len(results)-before});print(kind,name,page,status,flush=True)
  checks=logs[first:]; coverage.append({'Source Type':kind,'Name':name,'Geography':r.get(region,''),'URL':home,'Checks':len(checks),'Successful checks':sum(x['Status'].startswith('OK:') for x in checks),'Candidates':len(results)-initial})
 for row in results:row['Review Status']='Verified signals - pilot only'
 pending=[]; invalid=[]
 for row in rejected:
  reason=row['Validation Reason']; hard=reason in ('Excluded topic','Duplicate title/date')
  row['Review Status']='Rejected' if hard else 'Needs review'; (invalid if hard else pending).append(row)
 output_fields=fields+['Research Source','Review Status','Confidence','Engine Version','Commit','Research Provider','Validation Reason','Source Type','Validation Score','Score Breakdown']
 for filename,rows in [('candidate_events.csv',results),('pending_review.csv',pending),('rejected_candidates.csv',invalid)]:write(filename,rows,output_fields)
 for filename,rows in [('candidate_providers.csv',orgs),('candidate_venues.csv',places)]:write(filename,rows,['Name','Suggested URL','Evidence URL','Event','Decision'])
 write('proposed_event_updates.csv',updates,['Event ID','Title','Old date','Observed date','Observed status','Evidence URL','Decision','Observed end date','Observed city','Evidence type'])
 write('research_coverage.csv',coverage,['Source Type','Name','Geography','URL','Checks','Successful checks','Candidates'])
 write('research_log.csv',logs,['Engine Version','Commit','Provider','URL','Status','Candidates'])
 additions=stage(master_names,results,updates,orgs,places)
 integrity=all(hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==h for n,h in hashes.items())
 (OUT/'research_summary.json').write_text(json.dumps({'version':VERSION,'completed_at':dt.datetime.now(dt.timezone.utc).isoformat(),'scope':'full research' if os.getenv('RESEARCH_SCOPE')=='full' else '85-record pilot','staged_additions':additions,'threshold':THRESHOLD,'master_hashes_unchanged':integrity,'successful_records':sum(x['Successful checks']>0 for x in coverage),'publication_status':'staged only','batch_start':offset,'total_eligible':total_jobs,'selected':len(jobs),'attempted':len(coverage),'by_source':dict(Counter(x['Source Type'] for x in coverage)),'verified_signals':len(results),'needs_review':len(pending),'rejected':len(invalid),'providers':len(orgs),'venues':len(places),'proposed_updates':len(updates)},indent=2))
 assert all(hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==h for n,h in hashes.items()), 'Master file changed'
 print('Pilot complete; master hashes unchanged')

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
 assert generic_url('https://example.org/events')
 assert generic_url('https://example.org/events//test')
 assert not generic_url('https://example.org/events/quantum')
 assert title_matches('Quantum conference','Quantum conference 2027')
 assert not title_matches('University homepage','Quantum conference')
 assert date_key('02 December 2026')==date_key('2026-12-02')
 assert EXCLUDE.search('Applying to university through UCAS')
 assert RELEVANT.search('Quantum technology conference')
 assert is_uk('Northern Ireland')
 assert not is_uk('Europe')
 assert len(select([{'r':'UK','u':'https://a'},{'r':'Europe','u':'https://b'}],'r','u',1,1))==2
 assert THRESHOLD==75
 assert title_matches('DSEI','DSEI 2027')
 assert STRONG.search('Future Armoured Vehicles Survivability')
 assert similar_event('Security & Policing 2027','Security and Policing 2027')
 assert not similar_event('Quantum conference','Food exhibition')
 print('V0.12 regression tests passed',file=__import__('sys').stderr,flush=True)
if __name__=='__main__':
 self_test()
 import sys
 if '--plan' in sys.argv:print(json.dumps(batch_plan()))
 elif '--self-test' not in sys.argv:run()
