from typing import Any
from urllib.parse import quote

from ..base import EcomAdapter
from ..cache import cache
from ..errors import NotFoundError
from ..http import make_client
from ..models import Price, ProductDetails, SearchHit
from ..registry import register_adapter


def _parse_price(raw: Any) -> float | None:
    if raw is None:
        return None
    s = str(raw).replace("Rs.", "").replace("₹", "").replace(",", "").strip()
    try:
        return float(s.split()[0])
    except (ValueError, IndexError):
        return None


@register_adapter
class ModoAdapter(EcomAdapter):
    name = "in.modo.store"
    base_url = "https://in.modo.store"
    domain_patterns = ["in.modo.store"]
    supports_search = True
    supports_id_lookup = False
    description = (
        "Aqara India (via Modo) — smart-home hubs, sensors, switches, cameras, automation."
    )
    categories = ["smart_home", "iot", "home_automation"]

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        key = f"modo:search:{query}:{limit}"
        cached: list[SearchHit] | None = cache.get(key)
        if cached is not None:
            return cached

        # Shopify stores expose a lightweight predictive search endpoint.
        url = (
            f"{self.base_url}/search/suggest.json"
            f"?q={quote(query)}&resources[type]=product&resources[limit]={limit}"
        )
        async with make_client() as client:
            r = await client.get(url)
            r.raise_for_status()
            data = r.json()

        hits: list[SearchHit] = []
        products = data.get("resources", {}).get("results", {}).get("products", [])
        for p in products[:limit]:
            price_amount = _parse_price(p.get("price"))
            hits.append(
                SearchHit(
                    site=self.name,
                    title=p.get("title", ""),
                    url=f"{self.base_url}{p.get('url', '')}",
                    image=p.get("image"),
                    price=Price(amount=price_amount) if price_amount is not None else None,
                    product_id=str(p.get("id")) if p.get("id") else None,
                )
            )
        cache.set(key, hits)
        return hits

    async def get_details(self, url_or_id: str) -> ProductDetails:
        if url_or_id.startswith("http"):
            product_url = url_or_id.rstrip("/")
        else:
            product_url = f"{self.base_url}/products/{url_or_id}"

        json_url = product_url + ".json"
        key = f"modo:details:{product_url}"
        cached: ProductDetails | None = cache.get(key)
        if cached is not None:
            return cached

        async with make_client() as client:
            r = await client.get(json_url)
            if r.status_code == 404:
                raise NotFoundError(f"Product not found at {product_url}")
            r.raise_for_status()
            data = r.json().get("product", {})

        variants = data.get("variants") or []
        first = variants[0] if variants else {}

        price: Price | None = None
        amount = _parse_price(first.get("price"))
        if amount is not None:
            price = Price(
                amount=amount,
                original=_parse_price(first.get("compare_at_price")),
            )

        details = ProductDetails(
            site=self.name,
            title=data.get("title", ""),
            url=product_url,
            product_id=str(data.get("id", "")) or None,
            description=data.get("body_html"),
            images=[img["src"] for img in data.get("images", []) if img.get("src")],
            price=price,
            availability="in_stock" if first.get("available") else "out_of_stock",
            seller=data.get("vendor"),
        )
        cache.set(key, details)
        return details
