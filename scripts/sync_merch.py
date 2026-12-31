import json
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse, quote

STORE = "https://thesecretlantern.printful.me"

class StoreParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.data = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "div" and attrs.get("id") == "app" and attrs.get("data-page"):
            self.data = json.loads(attrs["data-page"])

def fetch():
    request = Request(STORE + "/", headers={
        "User-Agent": "SecretLanternCatalogSync/1.0",
        "Accept": "text/html",
    })
    with urlopen(request, timeout=30) as response:
        parser = StoreParser()
        parser.feed(response.read().decode("utf-8"))
    if not parser.data or parser.data.get("component") != "StoreFront":
        raise ValueError("Unexpected Printful storefront format")
    props = parser.data["props"]
    if props["storeData"]["storeDomain"] != "thesecretlantern":
        raise ValueError("Unexpected store")
    items = props["products"]
    if not isinstance(items, list) or not items:
        raise ValueError("Empty or invalid catalog; retaining previous feed")
    products = []
    for item in items:
        image = item["imageUrl"]
        parsed = urlparse(image)
        if parsed.scheme != "https" or parsed.hostname != "cdn.printful.me":
            raise ValueError("Unexpected image host")
        price = item["min_price"]
        if not isinstance(price, (int, float)) or price < 0:
            raise ValueError("Invalid price")
        products.append({
            "id": item["id"],
            "title": item["name"],
            "price": price,
            "imageUrl": image,
            "productUrl": STORE + "/product/" + quote(item["slug"], safe=""),
        })
    return products

if __name__ == "__main__":
    products = fetch()
    path = Path("public/merch.json")
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "products": products,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    print("Merchandise products:", len(products))
