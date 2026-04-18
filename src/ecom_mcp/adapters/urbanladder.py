import json
from typing import Any
from urllib.parse import quote

from selectolax.parser import HTMLParser

from ..base import EcomAdapter
from ..cache import cache
from ..errors import BlockedError
from ..http import make_client
from ..models import Price, ProductDetails, Rating, SearchHit
from ..registry import register_adapter


def _extract_jsonld_product(html: str) -> dict[str, Any] | None:
    tree = HTMLParser(html)
    for node in tree.css('script[type="application/ld+json"]'):
        raw = node.text()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        # JSON-LD blocks may be dicts, lists, or wrapped in @graph.
        candidates = data if isinstance(data, list) else [data]
        for d in candidates:
            if isinstance(d, dict) and d.get("@graph"):
                candidates.extend(d["@graph"])
            if isinstance(d, dict) and d.get("@type") == "Product":
                return d
    return None


def _parse_price_from_offers(offers: Any) -> Price | None:
    if not offers:
        return None
    if isinstance(offers, list):
        offers = offers[0]
    if not isinstance(offers, dict):
        return None
    try:
        amount = float(offers["price"])
    except (KeyError, ValueError, TypeError):
        return None
    return Price(amount=amount, currency=offers.get("priceCurrency", "INR"))


@register_adapter
class UrbanLadderAdapter(EcomAdapter):
    name = "urbanladder.com"
    base_url = "https://www.urbanladder.com"
    domain_patterns = ["urbanladder.com"]
    supports_search = True
    supports_id_lookup = False
    description = "Urban Ladder — Indian furniture and home decor retailer."
    categories = ["furniture", "home_decor", "lighting", "mattress"]

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        key = f"ul:search:{query}:{limit}"
        cached: list[SearchHit] | None = cache.get(key)
        if cached is not None:
            return cached

        url = f"{self.base_url}/products?q={quote(query)}"
        async with make_client() as client:
            r = await client.get(url)
            if r.status_code in (403, 429):
                raise BlockedError(f"Urban Ladder returned {r.status_code}")
            r.raise_for_status()
            tree = HTMLParser(r.text)

        hits: list[SearchHit] = []
        # Urban Ladder renders result tiles — selectors may shift; we try a few.
        cards = tree.css("div.product-tile, article.product, li.grid-product")
        for card in cards[:limit]:
            link = card.css_first("a[href]")
            if not link:
                continue
            href = link.attributes.get("href", "") or ""
            title_el = card.css_first(".product-name, .product-title, h3")
            price_el = card.css_first(".price, .product-price, .offer-price")
            img_el = card.css_first("img")

            price: Price | None = None
            if price_el:
                raw = price_el.text(strip=True).replace("₹", "").replace(",", "").strip()
                try:
                    price = Price(amount=float(raw.split()[0]))
                except (ValueError, IndexError):
                    pass

            hits.append(
                SearchHit(
                    site=self.name,
                    title=title_el.text(strip=True) if title_el else "",
                    url=href if href.startswith("http") else f"{self.base_url}{href}",
                    image=(img_el.attributes.get("src") or img_el.attributes.get("data-src"))
                    if img_el
                    else None,
                    price=price,
                )
            )
        cache.set(key, hits)
        return hits

    async def get_details(self, url_or_id: str) -> ProductDetails:
        product_url = (
            url_or_id if url_or_id.startswith("http") else f"{self.base_url}/products/{url_or_id}"
        )
        key = f"ul:details:{product_url}"
        cached: ProductDetails | None = cache.get(key)
        if cached is not None:
            return cached

        async with make_client() as client:
            r = await client.get(product_url)
            if r.status_code in (403, 429):
                raise BlockedError(f"Urban Ladder returned {r.status_code}")
            r.raise_for_status()
            html = r.text

        ld = _extract_jsonld_product(html)
        if ld is None:
            details = ProductDetails(site=self.name, title="", url=product_url)
            cache.set(key, details)
            return details

        images = ld.get("image", [])
        if isinstance(images, str):
            images = [images]

        brand = ld.get("brand")
        seller = brand.get("name") if isinstance(brand, dict) else brand

        rating: Rating | None = None
        if agg := ld.get("aggregateRating"):
            try:
                rating = Rating(
                    value=float(agg.get("ratingValue", 0)),
                    count=int(agg.get("reviewCount") or agg.get("ratingCount") or 0),
                )
            except (ValueError, TypeError):
                rating = None

        details = ProductDetails(
            site=self.name,
            title=ld.get("name", ""),
            url=product_url,
            product_id=ld.get("sku") or ld.get("mpn"),
            description=ld.get("description"),
            images=images,
            price=_parse_price_from_offers(ld.get("offers")),
            rating=rating,
            seller=seller,
        )
        cache.set(key, details)
        return details
