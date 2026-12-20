import os, json, html, hashlib, datetime as dt, urllib.request, urllib.parse, xml.etree.ElementTree as ET, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public'; OUT.mkdir(exist_ok=True)
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def fetch(url, params=None):
    if params: url += '?'+urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'KERN personal feed collector/1.0'}),timeout=30) as r:
        raw=r.read(12_000_001)
        if len(raw)>12_000_000: raise ValueError('response too large')
        return raw
def get(url,params=None): return json.loads(fetch(url,params))
def ident(s): return hashlib.sha256(s.encode()).hexdigest()[:24]
def read(name):
    try: return json.loads((OUT/(name+'.json')).read_text())
    except (OSError,ValueError): return {}
def write(name,obj):
    p=OUT/(name+'.json'); tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)); tmp.replace(p)
def ticketmaster():
    key=os.environ.get('TICKETMASTER_API_KEY');
    if not key: raise ValueError('missing key')
    out=[]
    for page in range(3):
        data=get('https://app.ticketmaster.com/discovery/v2/events.json',{'apikey':key,'countryCode':'GB','classificationName':'music','sort':'onSaleStartDate,desc','size':100,'page':page})
        for e in data.get('_embedded',{}).get('events',[]):
            emb=e.get('_embedded',{}); artists=[a['name'] for a in emb.get('attractions',[]) if a.get('name')]; venue=next(iter(emb.get('venues',[])),{}); date=e.get('dates',{}).get('start',{}).get('localDate',''); sale=e.get('sales',{}).get('public',{}).get('startDateTime','')
            out.append(dict(id='tm:'+e['id'],title=e['name'],artist=artists[0] if artists else e['name'],artists=artists,summary=' · '.join(filter(None,[date,venue.get('name'),venue.get('city',{}).get('name'),'On sale '+sale if sale else ''])),source='Ticketmaster',url=e.get('url',''),event_date=date,on_sale=sale))
        if page+1>=data.get('page',{}).get('totalPages',0): break
        time.sleep(.3)
    return out

def kev():
    data=get('https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json')
    return [dict(id=e['cveID'],title=e['cveID']+' · '+e['vulnerabilityName'],summary=e['shortDescription'],vendor=e['vendorProject'],product=e['product'],added=e['dateAdded'],action=e['requiredAction'],source='CISA KEV',url='https://www.cisa.gov/known-exploited-vulnerabilities-catalog') for e in sorted(data['vulnerabilities'],key=lambda x:x['dateAdded'],reverse=True)[:100]]
def trivia():
    data=get('https://opentdb.com/api.php',{'amount':50,'type':'multiple'})
    if data['response_code']!=0: raise ValueError('trivia unavailable')
    return [dict(id=ident(e['question']),question=html.unescape(e['question']),answer=html.unescape(e['correct_answer']),correct_answer=html.unescape(e['correct_answer']),incorrect_answers=[html.unescape(x) for x in e['incorrect_answers']],title=html.unescape(e['question']),correct=html.unescape(e['correct_answer']),options=[html.unescape(x) for x in e['incorrect_answers']+[e['correct_answer']]],category=e['category'],difficulty=e['difficulty'],source='Open Trivia DB (CC BY-SA 4.0)',url='https://opentdb.com/') for e in data['results']]
def rss(url,label):
    root=ET.fromstring(fetch(url)); out=[]
    for e in root.findall('.//item')+root.findall('.//{http://www.w3.org/2005/Atom}entry'):
        def field(k): return e.findtext(k) or e.findtext('{http://www.w3.org/2005/Atom}'+k) or ''
        title=field('title'); link=field('link'); atom=e.find('{http://www.w3.org/2005/Atom}link'); link=link or (atom.get('href','') if atom is not None else '')
        if title and link.startswith('https://'): out.append(dict(id=ident(link),title=title,artist='',summary=title,source=label,url=link))
    return out[:100]
def run():
    config=json.loads((ROOT/'sources.json').read_text()); health={}
    jobs={'backstage':[],'ti':[('CISA KEV',kev)],'trivia':[('Open Trivia DB',trivia)]}
    if os.environ.get('TICKETMASTER_API_KEY'):
        jobs['backstage'].append(('Ticketmaster',ticketmaster))
    for f in config.get('rss',[]): jobs.setdefault(f['feed'],[]).append((f['name'],lambda f=f:rss(f['url'],f['name'])))
    for feed, sources in jobs.items():
        old=read(feed); items={x['id']:x for x in old.get('items',[])}; success=False
        for name,fn in sources:
            try:
                rows=fn(); success=True; health[name]={'status':'ok','count':len(rows),'checked_at':now()}
                for x in rows:
                    x['first_seen']=items.get(x['id'],{}).get('first_seen') or now(); items[x['id']]=x
            except Exception as e: health[name]={'status':'error','error':type(e).__name__,'checked_at':now()}
        if success:
            rows=sorted(items.values(),key=lambda x:x.get('added') or x.get('first_seen',''),reverse=True)[:100]
            write(feed,dict(schema=1,generated_at=now(),date=dt.date.today().isoformat(),items=rows,health={n:health[n] for n,_ in sources}))
    write('health',dict(schema=1,generated_at=now(),sources=health))
    print(json.dumps(health)); return 0 if any(x['status']=='ok' for x in health.values()) else 1
if __name__=='__main__': raise SystemExit(run())
