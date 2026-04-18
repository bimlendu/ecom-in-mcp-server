"""IKEA India — browser-path adapter.

IKEA uses stable testids and semantic class prefixes (pip-/plp-) in their PLP.
Signals we rely on:
  - .plp-fragment-wrapper = product card
  - [data-testid^="plp-compact-compare-checkbox-"] embeds the article number
  - [class*="__name"] = product name (BILLY)
  - [class*="__description"] = product description (Bookcase, white, ...)
  - [class*="__current-price"] = price string ("Rs.8,990Rs. 8990")
  - Rating/reviews extracted via regex on the card's textContent
    ("Review: 4.6 out of 5 stars. Total reviews: (2646)")
"""

from textwrap import dedent
from typing import Any
from urllib.parse import quote

from ..base import EcomAdapter
from ..errors import BrowserRequiredError
from ..models import FetchPlan, Price, ProductDetails, Rating, SearchHit
from ..registry import register_adapter

_SEARCH_EXTRACT_JS = dedent("""\
    (() => {
      const cards = document.querySelectorAll('.plp-fragment-wrapper');
      const hits = [];
      for (const card of cards) {
        const cb = card.querySelector('[data-testid^="plp-compact-compare-checkbox-"]');
        const articleNumber = cb
          ? (cb.getAttribute('data-testid').match(/-(\\d+)-/) || [])[1]
          : null;
        if (!articleNumber) continue;

        const nameEl = card.querySelector('[class*="__name"]');
        const descEl = card.querySelector('[class*="__description"]');
        const name = nameEl ? nameEl.textContent.trim() : '';
        const desc = descEl ? descEl.textContent.trim() : '';
        const title = [name, desc].filter(Boolean).join(' ').trim() || null;

        const priceEl = card.querySelector('[class*="__current-price"]')
          || card.querySelector('.plp-price');
        const priceText = priceEl ? priceEl.textContent.trim() : null;

        const a = card.querySelector('a[href*="/p/"]');
        let path = null;
        if (a) {
          try { path = new URL(a.getAttribute('href'), location.origin).pathname; }
          catch (e) { path = null; }
        }

        const imgEl = card.querySelector('img');
        const image = imgEl ? imgEl.getAttribute('src') : null;

        const txt = card.textContent;
        const ratingMatch = txt.match(/Review:\\s*(\\d+(?:\\.\\d+)?)\\s*out of\\s*5/);
        const reviewMatch = txt.match(/Total reviews:\\s*\\(([\\d,]+)\\)/);

        hits.push({
          article_number: articleNumber,
          title,
          path,
          image,
          price_text: priceText,
          rating_text: ratingMatch ? ratingMatch[1] : null,
          reviews_text: reviewMatch ? reviewMatch[1] : null,
        });
      }
      return hits;
    })()
""")

_DETAILS_EXTRACT_JS = dedent("""\
    (() => {
      // IKEA PDPs use .pip-header-section__title (name) and .pip-header-section__description
      const nameEl = document.querySelector('.pip-header-section__title')
        || document.querySelector('[class*="header-section__title"]');
      const descEl = document.querySelector('.pip-header-section__description')
        || document.querySelector('[class*="header-section__description"]');
      const name = nameEl ? nameEl.textContent.trim() : '';
      const desc = descEl ? descEl.textContent.trim() : '';
      const title = [name, desc].filter(Boolean).join(' ').trim() || document.title;

      // Price
      const priceEl = document.querySelector('.pip-price__integer, [class*="price__integer"]')
        || document.querySelector('.pip-price');
      const priceText = priceEl ? priceEl.textContent.trim() : null;

      // Article number from URL: /in/en/p/<slug>-<digits>/
      const m = location.pathname.match(/-(\\d+)\\/?$/);
      const articleNumber = m ? m[1] : null;

      // Images: main product gallery
      const images = Array.from(document.querySelectorAll('img'))
        .map(i => i.getAttribute('src'))
        .filter(s => s && s.includes('/images/products/'))
        .slice(0, 6);

      // Rating and reviews — IKEA shows "Review: N.N out of 5"
      const txt = document.body ? document.body.textContent : '';
      const ratingMatch = txt.match(/Review:\\s*(\\d+(?:\\.\\d+)?)\\s*out of\\s*5/);
      const reviewMatch = txt.match(/Total reviews:\\s*\\(([\\d,]+)\\)/);

      // Feature bullets
      const bullets = Array.from(document.querySelectorAll(
        '.pip-product-details__container li, [class*="details"] li'
      ))
        .map(li => li.textContent.trim()).filter(t => t.length && t.length < 300).slice(0, 10);

      return {
        article_number: articleNumber,
        title,
        price_text: priceText,
        rating_text: ratingMatch ? ratingMatch[1] : null,
        reviews_text: reviewMatch ? reviewMatch[1] : null,
        images,
        bullets,
      };
    })()
""")


def _parse_ikea_price(text: str | None) -> float | None:
    """Parse IKEA's 'Rs.8,990Rs. 8990' format — we just grab the first integer."""
    if not text:
        return None
    import re

    m = re.search(r"([\d,]+)", text)
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _parse_int(text: str | None) -> int | None:
    if not text:
        return None
    try:
        return int(text.replace(",", ""))
    except (ValueError, TypeError):
        return None


def _parse_float(text: str | None) -> float | None:
    if not text:
        return None
    try:
        return float(text)
    except (ValueError, TypeError):
        return None


@register_adapter
class IkeaInAdapter(EcomAdapter):
    name = "ikea.com/in"
    base_url = "https://www.ikea.com/in/en"
    domain_patterns = ["ikea.com/in", "ikea.com"]
    supports_search = True
    supports_id_lookup = False
    needs_browser = True
    description = "IKEA India — furniture, home furnishings, kitchen, lighting, storage."
    categories = ["furniture", "home_decor", "kitchen", "lighting", "storage"]

    def fetch_plan_for_search(self, query: str, limit: int = 10) -> FetchPlan:
        return FetchPlan(
            url=f"{self.base_url}/search/?q={quote(query)}",
            extract_js=_SEARCH_EXTRACT_JS,
            wait_for=".plp-fragment-wrapper",
            hint=(
                "After javascript_tool returns the product list, call "
                f"parse_browser_search(site='{self.name}', raw=<that list>, query={query!r})."
            ),
        )

    def fetch_plan_for_details(self, url_or_id: str) -> FetchPlan:
        url = url_or_id if url_or_id.startswith("http") else f"{self.base_url}/p/{url_or_id}/"
        return FetchPlan(
            url=url,
            extract_js=_DETAILS_EXTRACT_JS,
            wait_for='[class*="header-section__title"]',
            hint=(
                "After javascript_tool returns the product dict, call "
                f"parse_browser_product(site='{self.name}', raw=<that dict>, url={url!r})."
            ),
        )

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        raise BrowserRequiredError(plan=self.fetch_plan_for_search(query, limit))

    async def get_details(self, url_or_id: str) -> ProductDetails:
        raise BrowserRequiredError(plan=self.fetch_plan_for_details(url_or_id))

    def parse_browser_search(self, raw: list[dict[str, Any]], query: str) -> list[SearchHit]:
        hits: list[SearchHit] = []
        for item in raw:
            article = item.get("article_number")
            if not article:
                continue
            title = item.get("title") or ""
            path = item.get("path") or ""
            url = f"https://www.ikea.com{path}" if path.startswith("/") else path

            price_amount = _parse_ikea_price(item.get("price_text"))
            price = Price(amount=price_amount) if price_amount is not None else None

            rating: Rating | None = None
            r_val = _parse_float(item.get("rating_text"))
            r_cnt = _parse_int(item.get("reviews_text"))
            if r_val is not None:
                rating = Rating(value=r_val, count=r_cnt or 0)

            hits.append(
                SearchHit(
                    site=self.name,
                    title=title,
                    url=url,
                    image=item.get("image"),
                    price=price,
                    rating=rating,
                    product_id=article,
                )
            )
        return hits

    def parse_browser_product(self, raw: dict[str, Any], url: str) -> ProductDetails:
        title = raw.get("title") or ""
        article = raw.get("article_number")

        price_amount = _parse_ikea_price(raw.get("price_text"))
        price = Price(amount=price_amount) if price_amount is not None else None

        rating: Rating | None = None
        r_val = _parse_float(raw.get("rating_text"))
        r_cnt = _parse_int(raw.get("reviews_text"))
        if r_val is not None:
            rating = Rating(value=r_val, count=r_cnt or 0)

        bullets = raw.get("bullets") or []
        description = "\n".join(b for b in bullets if b) or None

        return ProductDetails(
            site=self.name,
            title=title,
            url=url,
            product_id=article,
            description=description,
            images=raw.get("images") or [],
            price=price,
            rating=rating,
        )
