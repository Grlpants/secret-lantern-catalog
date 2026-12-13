
import json, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlparse, quote
from datetime import datetime, timezone, date
from zoneinfo import ZoneInfo

SLUGS = 'ashs-faves chriss-faves dans-faves diannas-faves raynes-faves seans-faves teagans-faves vals-faves'.split()

BASE = 'https://shop.thesecretlantern.com/omnibus/api/storefront/SDLP/collections/'


# STAFF PICKS

def fetch(slug):
    items = []

    for page in range(1, 101):
        url = BASE + slug + '?' + urlencode(dict(
            page=page,
            pageSize=24,
            locationId=540
        ))

        with urlopen(Request(url, headers={
            'Accept': 'application/json',
            'User-Agent': 'SecretLanternCatalogSync/1.0'
        }), timeout=30) as r:
            d = json.load(r)

        if d['slug'] != slug or d['currentPage'] != page or not isinstance(d['titles'], list):
            raise ValueError('Unexpected response: ' + slug)

        for p in d['titles']:
            cover = p.get('coverUrl') or ''

            if cover and urlparse(cover).scheme != 'https':
                raise ValueError('Unexpected cover URL')

            items.append({
                k: p.get(k)
                for k in ('title', 'author', 'isbn', 'coverUrl')
            })

        time.sleep(1)

        if page >= d['totalPages']:
            if len(items) != d['totalCount']:
                raise ValueError('Incomplete collection: ' + slug)

            return items

    raise ValueError('Pagination limit exceeded')


# NEW ARRIVALS

def fetch_new_arrivals():
    endpoint = BASE.removesuffix('collections/') + 'new-arrivals'

    url = endpoint + '?' + urlencode(dict(
        page=1,
        pageSize=24,
        locationId=540,
        facets='true'
    ))

    with urlopen(Request(url, headers={
        'Accept': 'application/json',
        'User-Agent': 'SecretLanternCatalogSync/1.0'
    }), timeout=30) as r:
        d = json.load(r)

    if d.get('shelvingCode') != 'NEWARRIVALS' or d.get('currentPage') != 1 or not isinstance(d.get('titles'), list):
        raise ValueError('Unexpected new arrivals response')

    items = []

    for item in d['titles'][:24]:
        if not item.get('isbn') or not item.get('title'):
            raise ValueError('Missing product identifier or title')

        if not any(
            x.get('locationId') == 540 and x.get('stock', 0) > 0
            for x in item.get('locationStocks', [])
        ):
            continue

        cover = item.get('coverUrl') or ''

        if cover and urlparse(cover).scheme != 'https':
            raise ValueError('Unexpected cover URL')

        items.append({
            k: item.get(k)
            for k in ('title', 'author', 'isbn', 'coverUrl')
        })

    return items


# PREORDERS

def fetch_preorders():
    endpoint = BASE.removesuffix('collections/') + 'preorders'

    items = []
    seen = set()
    today = datetime.now(ZoneInfo('America/Chicago')).date()

    for page in range(1, 101):
        url = endpoint + '?' + urlencode(dict(
            page=page,
            pageSize=24,
            locationId=540,
            facets='true'
        ))

        with urlopen(Request(url, headers={
            'Accept': 'application/json',
            'User-Agent': 'SecretLanternCatalogSync/1.0'
        }), timeout=30) as r:
            d = json.load(r)

        if (
            d.get('shelvingCode') != 'PREORDERS'
            or d.get('currentPage') != page
            or not isinstance(d.get('titles'), list)
        ):
            raise ValueError('Unexpected preorders response')

        for item in d['titles']:
            isbn = item.get('isbn')
            title = item.get('title')
            publication = item.get('publicationDate')

            if not isbn or not title or not publication:
                continue

            isbn = str(isbn)

            if isbn in seen:
                continue

            try:
                release = date.fromisoformat(publication[:10])
            except (ValueError, TypeError):
                continue

            if release <= today:
                continue

            cover = item.get('coverUrl') or ''

            if cover and urlparse(cover).scheme != 'https':
                raise ValueError('Unexpected cover URL')

            price = item.get('price')

            items.append({
                'isbn': isbn,
                'title': title,
                'author': item.get('author') or '',
                'coverUrl': cover or None,
                'releaseDate': release.isoformat(),
                'publicationDate': publication,
                'price': f'${price:.2f}' if isinstance(price, (int, float)) else None,
                'format': item.get('format'),
                'badge': item.get('badge'),
                'productUrl': 'https://shop.thesecretlantern.com/book/' + quote(isbn, safe='')
            })

            seen.add(isbn)

        if len(items) >= 24 or page >= d['totalPages']:
            items.sort(key=lambda p: p['releaseDate'])
            return items[:24]

        time.sleep(1)

    raise ValueError('Preorders pagination limit exceeded')


# SAVE JSON FILES

def write_json(filename, data):
    path = Path('public') / filename
    path.parent.mkdir(parents=True, exist_ok=True)

    tmp = path.with_suffix('.tmp')
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding='utf-8'
    )
    tmp.replace(path)


# RUN ALL CATALOG SYNCHRONIZATIONS

if __name__ == '__main__':
    result = {slug: fetch(slug) for slug in SLUGS}
    arrivals = fetch_new_arrivals()
    preorders = fetch_preorders()

    updated = datetime.now(timezone.utc).isoformat()

    write_json('staff-picks.json', result)

    write_json('new-arrivals.json', {
        'updatedAt': updated,
        'titles': arrivals
    })

    write_json('preorders.json', {
        'updatedAt': updated,
        'titles': preorders
    })

    print('Staff picks:', {
        k: len(v) for k, v in result.items()
    })

    print('New arrivals:', len(arrivals))
    print('Preorders:', len(preorders))
