"""Bounded educational research index: metadata and short excerpts, not full copies."""
import concurrent.futures,hashlib,json,requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin,urlparse
from pathlib import Path
SEEDS=['https://www.babypips.com/learn/forex/japanese-candlesticks-cheat-sheet','https://www.babypips.com/learn/forex/technical-analysis','https://www.babypips.com/learn/forex/session-overlaps','https://www.cmegroup.com/education/courses/trading-and-analysis/technical-analysis']
KEYS=('candle','chart','trend','session','support','resistance','forex','technical','indicator','moving-average','market','volatility','fundamental','economic','news','pivot','momentum','fibonacci','currency','exchange-rate','breakout','doji','hammer','engulf','bollinger','relative-strength','macd','risk')
def get(u):
 try:
  r=requests.get(u,headers={'User-Agent':'Mozilla/5.0 (compatible; VektorResearch/1.0)'},timeout=16);r.raise_for_status();s=BeautifulSoup(r.text,'html.parser');a=s.select_one('article') or s.select_one('main') or s
  for x in a.select('script,style,nav,footer,aside,form'):x.decompose()
  h=s.find('h1') or s.find('title');title=h.get_text(' ',strip=True) if h else ''
  paragraphs=[p.get_text(' ',strip=True) for p in a.select('p') if 55<=len(p.get_text(' ',strip=True))<=1100]
  links=[urljoin(u,x.get('href','')) for x in a.select('a[href]')]
  return {'url':u,'title':title,'words':sum(len(p.split()) for p in paragraphs),'headings':[h.get_text(' ',strip=True)[:100] for h in a.select('h2,h3')][:14],'summary_material':' '.join(paragraphs[:4])[:1300],'sha256':hashlib.sha256(' '.join(paragraphs).encode()).hexdigest()},links
 except Exception as e:return {'url':u,'error':type(e).__name__},[]
if __name__=='__main__':
 seen=set();queue=list(SEEDS);out=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
  while queue and len(out)<50 and len(seen)<260:
   batch=[]
   while queue and len(batch)<8:
    u=queue.pop(0).split('#')[0].split('?')[0]
    if u in seen:continue
    seen.add(u)
    if urlparse(u).hostname in ('www.babypips.com','www.cmegroup.com'):batch.append(u)
   if not batch:continue
   for item,links in pool.map(get,batch):
    if item.get('words',0)>=180 and item.get('title'):
     out.append(item);print(len(out),item['words'],item['title'][:85],flush=True)
    for link in links:
     p=urlparse(link);path=p.path.lower()
     if p.hostname=='www.babypips.com' and path.startswith('/learn/forex/') and any(k in path for k in KEYS) and link not in seen and link not in queue:queue.append(link)
    if len(out)>=50:break
 Path('forex_reading_index.json').write_text(json.dumps({'completed':len(out),'pages':out},ensure_ascii=False,indent=2))
 print('FINAL',len(out),'requested',50,'unique attempted',len(seen))
