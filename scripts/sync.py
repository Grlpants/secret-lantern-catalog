import json, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlparse
SLUGS='ashs-faves chriss-faves dans-faves diannas-faves raynes-faves seans-faves teagans-faves vals-faves'.split()
BASE='https://shop.thesecretlantern.com/omnibus/api/storefront/SDLP/collections/'
def fetch(slug):
    items=[]
    for page in range(1,101):
        url=BASE+slug+'?'+urlencode(dict(page=page,pageSize=24,locationId=540))
        with urlopen(Request(url,headers={'Accept':'application/json','User-Agent':'SecretLanternCatalogSync/1.0'}),timeout=30) as r:
            d=json.load(r)
        if d['slug']!=slug or d['currentPage']!=page or not isinstance(d['titles'],list): raise ValueError('Unexpected response: '+slug)
        for p in d['titles']:
            cover=p.get('coverUrl') or ''
            if cover and urlparse(cover).scheme!='https': raise ValueError('Unexpected cover URL')
            items.append({k:p.get(k) for k in ('title','author','isbn','coverUrl')})
        time.sleep(1)
        if page>=d['totalPages']:
            if len(items)!=d['totalCount']: raise ValueError('Incomplete collection: '+slug)
            return items
    raise ValueError('Pagination limit exceeded')
def fetch_new_arrivals():
    endpoint=BASE.removesuffix('collections/')+'new-arrivals'
    url=endpoint+'?'+urlencode(dict(page=1,pageSize=24,locationId=540,facets='true'))
    with urlopen(Request(url,headers={'Accept':'application/json','User-Agent':'SecretLanternCatalogSync/1.0'}),timeout=30) as r:
        d=json.load(r)
    if d.get('shelvingCode')!='NEWARRIVALS' or d.get('currentPage')!=1 or not isinstance(d.get('titles'),list):
        raise ValueError('Unexpected new arrivals response')
    items=[]
    for item in d['titles'][:24]:
        if not item.get('isbn') or not item.get('title'):
            raise ValueError('Missing product identifier or title')
        if not any(x.get('locationId')==540 and x.get('stock',0)>0 for x in item.get('locationStocks',[])):
            continue
        cover=item.get('coverUrl') or ''
        if cover and urlparse(cover).scheme!='https': raise ValueError('Unexpected cover URL')
        items.append({k:item.get(k) for k in ('title','author','isbn','coverUrl')})
    return items

if __name__=='__main__':
    result={slug:fetch(slug) for slug in SLUGS}
    arrivals=fetch_new_arrivals()
    path=Path('public/staff-picks.json'); path.parent.mkdir(exist_ok=True)
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(path)
    print({k:len(v) for k,v in result.items()})
    from datetime import datetime, timezone
    path=Path('public/new-arrivals.json')
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps({'updatedAt':datetime.now(timezone.utc).isoformat(),'titles':arrivals},ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(path)
    print('New arrivals:',len(arrivals))
