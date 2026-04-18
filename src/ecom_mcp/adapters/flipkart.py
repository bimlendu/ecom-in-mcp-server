"""Flipkart — browser-path adapter.

Flipkart is React-rendered with minified CSS class names that change on every
deploy, so we avoid class-based selectors entirely. Stable signals:
  - [data-id] attribute holds the PID
  - <img alt> contains the product title
  - Price divs match /^₹[\\d,]+$/
  - Rating divs match /^[0-5]\\.\\d$/
  - Review count matches /^\\([\\d,]+\\)$/

Query strings are redacted by claude-in-chrome, so we extract anchor.pathname
(not full href) and reconstruct URLs as `{base}{pathname}?pid={PID}`.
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
      const cards = document.querySelectorAll('[data-id]');
      const hits = [];
      for (const card of cards) {
        const pid = card.getAttribute('data-id');
        if (!pid) continue;

        // Title from first img[alt].
        const imgAlt = card.querySelector('img[alt]');
        const title = imgAlt ? imgAlt.getAttribute('alt') : null;

        // Image: first non-data: src.
        const imgSrc = Array.from(card.querySelectorAll('img'))
          .map(i => i.getAttribute('src'))
          .find(s => s && !s.startsWith('data:')) || null;

        // Anchor path (strip query string — that gets redacted).
        const a = card.querySelector('a[href]');
        let path = null;
        if (a) {
          try { path = new URL(a.getAttribute('href'), location.origin).pathname; }
          catch (e) { path = null; }
        }

        const allEls = Array.from(card.querySelectorAll('div, span'));
        const pricePattern = /^₹([\\d,]+)$/;
        const priceEls = allEls.filter(e => pricePattern.test(e.textContent.trim()));
        const prices = priceEls.map(e => Number(e.textContent.trim().replace(/[^\\d]/g, '')))
          .filter(n => n > 0);
        prices.sort((a, b) => a - b);
        const priceCurrent = prices[0] ?? null;
        const priceOriginal = prices.length > 1 ? prices[prices.length - 1] : null;

        const ratingEl = allEls.find(e => {
          const t = e.textContent.trim();
          return /^[0-5]\\.\\d$/.test(t) && e.children.length <= 1;
        });
        const reviewCountEl = allEls.find(e => /^\\([\\d,]+\\)$/.test(e.textContent.trim()));

        hits.push({
          pid,
          title,
          path,
          image: imgSrc,
          price_current: priceCurrent,
          price_original: priceOriginal,
          rating_text: ratingEl ? ratingEl.textContent.trim() : null,
          reviews_text: reviewCountEl ? reviewCountEl.textContent.trim() : null,
        });
      }
      return hits;
    })()
""")

# Flipkart product detail page — structure varies by category. We grab what we
# can reliably: title (h1 or page title), price (div.text = "₹...."), images
# from any [loading="lazy"] rukminim URLs, bullets from list items.
_DETAILS_EXTRACT_JS = dedent("""\
    (() => {
      const pidMatch = location.search.match(/pid=([A-Z0-9]+)/);
      const pid = pidMatch ? pidMatch[1] : null;

      const h1 = document.querySelector('h1') || document.querySelector('[class*="B_NuCI"]');
      const title = h1 ? h1.textContent.trim() : document.title;

      // Collect all distinct ₹XXX texts on the page (current + MRP).
      const priceEls = Array.from(document.querySelectorAll('div, span'))
        .filter(e => /^₹[\\d,]+$/.test(e.textContent.trim()));
      const prices = [...new Set(priceEls.map(e =>
        Number(e.textContent.trim().replace(/[^\\d]/g, ''))))]
        .filter(n => n > 0).sort((a, b) => a - b);

      // Images: rukminim URLs.
      const images = Array.from(document.querySelectorAll('img'))
        .map(i => i.getAttribute('src'))
        .filter(s => s && s.includes('rukminim') && !s.startsWith('data:'))
        .slice(0, 6);

      // Rating: first standalone X.X decimal on page.
      const allEls = Array.from(document.querySelectorAll('div, span'));
      const ratingEl = allEls.find(e => {
        const t = e.textContent.trim();
        return /^[0-5]\\.\\d$/.test(t) && e.children.length <= 1;
      });
      // Review count can be "X,XXX Ratings" near the rating.
      const reviewsEl = allEls.find(e => /[\\d,]+\\s*Ratings?\\b/i.test(e.textContent.trim())
        && e.textContent.trim().length < 60);

      // Availability/stock
      const oos = document.querySelector('[class*="OutOfStock"]') ||
        Array.from(allEls).find(e => /out\\s*of\\s*stock/i.test(e.textContent) &&
          e.textContent.length < 40);

      // Bullets / highlights
      const bullets = Array.from(document.querySelectorAll('li'))
        .map(li => li.textContent.trim()).filter(t => t.length > 0 && t.length < 300)
        .slice(0, 10);

      return {
        pid,
        title,
        price_current: prices[0] ?? null,
        price_original: prices.length > 1 ? prices[prices.length - 1] : null,
        rating_text: ratingEl ? ratingEl.textContent.trim() : null,
        reviews_text: reviewsEl ? reviewsEl.textContent.trim() : null,
        images,
        availability: oos ? 'out_of_stock' : 'in_stock',
        bullets,
      };
    })()
""")


def _parse_rating(text: str | None) -> float | None:
    if not text:
        return None
    try:
        return float(text)
    except (ValueError, TypeError):
        return None


def _parse_review_count(text: str | None) -> int | None:
    if not text:
        return None
    import re

    m = re.search(r"([\d,]+)", text)
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return None


@register_adapter
class FlipkartAdapter(EcomAdapter):
    name = "flipkart.com"
    base_url = "https://www.flipkart.com"
    domain_patterns = ["flipkart.com"]
    supports_search = True
    supports_id_lookup = False
    needs_browser = True
    is_generalist = True
    description = (
        "Flipkart — general Indian marketplace: electronics, fashion, home, books, groceries."
    )

    def fetch_plan_for_search(self, query: str, limit: int = 10) -> FetchPlan:
        return FetchPlan(
            url=f"{self.base_url}/search?q={quote(query)}",
            extract_js=_SEARCH_EXTRACT_JS,
            wait_for="[data-id]",
            hint=(
                "After javascript_tool returns the product list, call "
                f"parse_browser_search(site='{self.name}', raw=<that list>, query={query!r})."
            ),
        )

    def fetch_plan_for_details(self, url_or_id: str) -> FetchPlan:
        # Flipkart product URLs are of form: /<slug>/p/itm<hex>?pid=<PID>
        # If caller passes a PID alone, we can't build a canonical URL without
        # the slug portion, so we use search redirect: /search?q=pid:<PID>
        # is not supported. Best-effort: require a full URL.
        if not url_or_id.startswith("http"):
            raise ValueError(
                "flipkart.com requires a full product URL (slug/p/itm<hex>?pid=<PID>); "
                "use search_products to get URLs."
            )
        return FetchPlan(
            url=url_or_id,
            extract_js=_DETAILS_EXTRACT_JS,
            wait_for="h1",
            hint=(
                "After javascript_tool returns the product dict, call "
                f"parse_browser_product(site='{self.name}', raw=<that dict>, url={url_or_id!r})."
            ),
        )

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        raise BrowserRequiredError(plan=self.fetch_plan_for_search(query, limit))

    async def get_details(self, url_or_id: str) -> ProductDetails:
        raise BrowserRequiredError(plan=self.fetch_plan_for_details(url_or_id))

    def parse_browser_search(self, raw: list[dict[str, Any]], query: str) -> list[SearchHit]:
        hits: list[SearchHit] = []
        for item in raw:
            pid = item.get("pid")
            if not pid:
                continue
            title = item.get("title") or ""
            path = item.get("path")
            url = f"{self.base_url}{path}?pid={pid}" if path else f"{self.base_url}/?pid={pid}"

            price: Price | None = None
            current = item.get("price_current")
            if current:
                price = Price(amount=float(current), original=item.get("price_original"))

            rating: Rating | None = None
            r_val = _parse_rating(item.get("rating_text"))
            r_cnt = _parse_review_count(item.get("reviews_text"))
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
                    product_id=pid,
                )
            )
        return hits

    def parse_browser_product(self, raw: dict[str, Any], url: str) -> ProductDetails:
        title = raw.get("title") or ""
        pid = raw.get("pid")

        price: Price | None = None
        current = raw.get("price_current")
        if current:
            price = Price(amount=float(current), original=raw.get("price_original"))

        rating: Rating | None = None
        r_val = _parse_rating(raw.get("rating_text"))
        r_cnt = _parse_review_count(raw.get("reviews_text"))
        if r_val is not None:
            rating = Rating(value=r_val, count=r_cnt or 0)

        bullets = raw.get("bullets") or []
        description = "\n".join(b for b in bullets if b) or None

        return ProductDetails(
            site=self.name,
            title=title,
            url=url,
            product_id=pid,
            description=description,
            images=raw.get("images") or [],
            price=price,
            rating=rating,
            availability=raw.get("availability"),
        )
