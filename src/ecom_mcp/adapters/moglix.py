"""Moglix — browser-path adapter.

Moglix is an Angular SPA; SSR does NOT pre-render products. A real browser must
load the page and let client-side hydration populate the card list.

Known limitation: Moglix's server-side search classifier aggressively rewrites
query strings into "unrefined" for many inputs and returns zero results —
even when the same query in the site's own UI would work. If search returns
no results, suggest the user try a category URL via get_product_details instead.

Stable signals:
  - product URLs: /<slug>/mp/msn<hex>
  - card container class: "prouct-card-container" (sic — their CSS typo is stable)
  - title: img[alt]
  - prices: divs/spans matching /^₹[\\d,]+/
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
      // Find all product anchors (search page or category listing page both use /mp/msn URLs).
      const anchors = Array.from(document.querySelectorAll('a[href*="/mp/msn"]'));
      // Deduplicate by MSN, since Moglix repeats anchors for title + image.
      const seen = new Set();
      const hits = [];
      for (const a of anchors) {
        const href = a.getAttribute('href') || '';
        const match = href.match(/\\/mp\\/(msn[a-z0-9]+)/i);
        if (!match) continue;
        const msn = match[1];
        if (seen.has(msn)) continue;
        seen.add(msn);

        // Walk up to card container.
        let card = a;
        for (let i = 0; i < 6 && card.parentElement; i++) {
          card = card.parentElement;
          if (card.className && typeof card.className === 'string'
              && card.className.includes('prouct-card-container')) break;
        }

        const imgAlt = card.querySelector('img[alt]');
        const title = imgAlt ? imgAlt.getAttribute('alt') : null;

        const imgSrc = Array.from(card.querySelectorAll('img'))
          .map(i => i.getAttribute('src'))
          .find(s => s && !s.startsWith('data:') && s.includes('cdn.moglix'));

        // Path without query string.
        let path = null;
        try { path = new URL(href, location.origin).pathname; } catch(e){}

        // Prices: any element with just "₹X,XXX" text.
        const pricePattern = /^₹([\\d,]+)$/;
        const allEls = Array.from(card.querySelectorAll('div, span'));
        const priceEls = allEls.filter(e => pricePattern.test(e.textContent.trim()));
        const prices = priceEls.map(e => Number(e.textContent.trim().replace(/[^\\d]/g, '')))
          .filter(n => n > 0);
        prices.sort((a, b) => a - b);
        const priceCurrent = prices[0] ?? null;
        const priceOriginal = prices.length > 1 ? prices[prices.length - 1] : null;

        // Rating: Moglix rarely shows inline ratings on listing; best-effort.
        const ratingEl = allEls.find(e => {
          const t = e.textContent.trim();
          return /^[0-5]\\.\\d$/.test(t) && e.children.length <= 1;
        });

        hits.push({
          msn,
          title,
          path,
          image: imgSrc || null,
          price_current: priceCurrent,
          price_original: priceOriginal,
          rating_text: ratingEl ? ratingEl.textContent.trim() : null,
        });
      }
      return hits;
    })()
""")

_DETAILS_EXTRACT_JS = dedent("""\
    (() => {
      const h1 = document.querySelector('h1');
      const title = h1 ? h1.textContent.trim() : document.title;

      const m = location.pathname.match(/\\/mp\\/(msn[a-z0-9]+)/i);
      const msn = m ? m[1] : null;

      // Prices anywhere on PDP
      const pricePattern = /^₹([\\d,]+)$/;
      const allEls = Array.from(document.querySelectorAll('div, span'));
      const priceEls = allEls.filter(e => pricePattern.test(e.textContent.trim()));
      const prices = [...new Set(priceEls.map(e =>
        Number(e.textContent.trim().replace(/[^\\d]/g, ''))))]
        .filter(n => n > 0).sort((a, b) => a - b);

      // Images (Moglix CDN)
      const images = Array.from(document.querySelectorAll('img'))
        .map(i => i.getAttribute('src'))
        .filter(s => s && s.includes('cdn.moglix') && !s.startsWith('data:'))
        .slice(0, 6);

      // Bullets / specs
      const bullets = Array.from(document.querySelectorAll('li, td'))
        .map(el => el.textContent.trim()).filter(t => t.length && t.length < 300).slice(0, 15);

      // Rating / reviews
      const txt = document.body ? document.body.innerText : '';
      const ratingMatch = txt.match(/(\\d+(?:\\.\\d+)?)\\s*\\/\\s*5\\b/);
      const reviewMatch = txt.match(/([\\d,]+)\\s*ratings?\\b/i);

      return {
        msn,
        title,
        price_current: prices[0] ?? null,
        price_original: prices.length > 1 ? prices[prices.length - 1] : null,
        rating_text: ratingMatch ? ratingMatch[1] : null,
        reviews_text: reviewMatch ? reviewMatch[1] : null,
        images,
        bullets,
      };
    })()
""")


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
class MoglixAdapter(EcomAdapter):
    name = "moglix.com"
    base_url = "https://www.moglix.com"
    domain_patterns = ["moglix.com"]
    supports_search = True
    supports_id_lookup = False
    needs_browser = True
    description = "Moglix — B2B marketplace for industrial supplies, tools, MRO, and construction."
    categories = ["industrial", "tools", "electrical", "safety", "mro", "hardware"]

    def fetch_plan_for_search(self, query: str, limit: int = 10) -> FetchPlan:
        return FetchPlan(
            url=f"{self.base_url}/search?q={quote(query)}",
            extract_js=_SEARCH_EXTRACT_JS,
            wait_for='a[href*="/mp/msn"]',
            hint=(
                "Moglix's search classifier often mis-interprets queries as 'unrefined' "
                "and returns no results. If you get zero hits, the query may simply not "
                f"resolve; consider browsing a category URL directly via get_product_details. "
                f"After javascript_tool runs, call "
                f"parse_browser_search(site='{self.name}', raw=<list>, query={query!r})."
            ),
        )

    def fetch_plan_for_details(self, url_or_id: str) -> FetchPlan:
        if not url_or_id.startswith("http"):
            raise ValueError(
                "moglix.com requires a full product URL (/<slug>/mp/msn<hex>); "
                "pass the URL returned by search_products."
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
            msn = item.get("msn")
            if not msn:
                continue
            title = item.get("title") or ""
            path = item.get("path") or ""
            url = f"{self.base_url}{path}" if path.startswith("/") else path

            price: Price | None = None
            current = item.get("price_current")
            if current:
                price = Price(amount=float(current), original=item.get("price_original"))

            rating: Rating | None = None
            r_val = _parse_float(item.get("rating_text"))
            if r_val is not None:
                rating = Rating(value=r_val, count=0)

            hits.append(
                SearchHit(
                    site=self.name,
                    title=title,
                    url=url,
                    image=item.get("image"),
                    price=price,
                    rating=rating,
                    product_id=msn,
                )
            )
        return hits

    def parse_browser_product(self, raw: dict[str, Any], url: str) -> ProductDetails:
        title = raw.get("title") or ""
        msn = raw.get("msn")

        price: Price | None = None
        current = raw.get("price_current")
        if current:
            price = Price(amount=float(current), original=raw.get("price_original"))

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
            product_id=msn,
            description=description,
            images=raw.get("images") or [],
            price=price,
            rating=rating,
        )
