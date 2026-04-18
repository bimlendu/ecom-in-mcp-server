"""Amazon.in — browser-path adapter.

Amazon serves bot-detection pages to non-browser clients, so this adapter
returns a FetchPlan containing JS for the LLM to execute via claude-in-chrome.
The JS extracts structured data directly from the page (raw HTML doesn't cross
the MCP boundary — claude-in-chrome redacts URL-like strings).
"""

from textwrap import dedent
from typing import Any
from urllib.parse import quote

from ..base import EcomAdapter
from ..errors import BrowserRequiredError
from ..models import FetchPlan, Price, ProductDetails, Rating, SearchHit
from ..registry import register_adapter

# JS extractor for search results. Runs in the Amazon search page's context,
# returns a compact list of product dicts. Field names match what
# `parse_browser_search` expects below.
_SEARCH_EXTRACT_JS = dedent("""\
    (() => {
      const cards = document.querySelectorAll('[data-component-type="s-search-result"]');
      const hits = [];
      for (const card of cards) {
        const asin = card.getAttribute('data-asin');
        if (!asin) continue;

        // Brand + title: Amazon uses two <h2> elements. The longer one is the title.
        const h2s = Array.from(card.querySelectorAll('h2')).map(h => h.textContent.trim());
        let title = null, brand = null;
        if (h2s.length >= 2) {
          title = h2s.reduce((a, b) => b.length > a.length ? b : a);
          brand = h2s.find(t => t !== title) || null;
        } else if (h2s.length === 1) {
          title = h2s[0];
        }

        const priceWhole = card.querySelector('.a-price .a-price-whole');
        const origOff = card.querySelector('.a-price.a-text-price .a-offscreen');
        const ratingEl = card.querySelector('[aria-label*="out of 5"]');
        // Plural "ratings" uniquely identifies the review-count link; the rating
        // link itself says "N out of 5 stars, rating details" (singular).
        const reviewsEl = card.querySelector('a[aria-label*="ratings"]');
        const imgEl = card.querySelector('img.s-image');

        hits.push({
          asin,
          title,
          brand,
          price_whole: priceWhole ? priceWhole.textContent.replace(/[,.\\s]/g, '') : null,
          original_price_text: origOff ? origOff.textContent.trim() : null,
          rating_aria: ratingEl ? ratingEl.getAttribute('aria-label') : null,
          reviews_aria: reviewsEl ? reviewsEl.getAttribute('aria-label') : null,
          image: imgEl ? imgEl.getAttribute('src') : null,
        });
      }
      return hits;
    })()
""")

# JS extractor for a product detail page (/dp/<ASIN>).
_DETAILS_EXTRACT_JS = dedent("""\
    (() => {
      const titleEl = document.querySelector('#productTitle');
      const priceEl = document.querySelector('.a-price .a-offscreen')
        || document.querySelector('#priceblock_ourprice')
        || document.querySelector('#priceblock_dealprice');
      const origEl = document.querySelector('.a-price.a-text-price .a-offscreen');
      const ratingEl = document.querySelector(
        '#acrPopover [aria-label*="out of 5"], [aria-label*="out of 5 stars"]'
      );
      const reviewsEl = document.querySelector('#acrCustomerReviewText');
      const brandEl = document.querySelector('#bylineInfo')
        || document.querySelector('a#bylineInfo');
      const availEl = document.querySelector('#availability span')
        || document.querySelector('#availability');
      // Main image(s)
      const imgs = Array.from(document.querySelectorAll('#altImages img, #landingImage'))
        .map(i => i.getAttribute('src') || i.getAttribute('data-old-hires'))
        .filter(Boolean);
      // Feature bullets
      const bullets = Array.from(document.querySelectorAll('#feature-bullets li span'))
        .map(s => s.textContent.trim()).filter(Boolean).slice(0, 10);

      // ASIN from URL or page
      const m = location.pathname.match(/\\/dp\\/([A-Z0-9]{10})/);
      return {
        asin: m ? m[1] : null,
        title: titleEl ? titleEl.textContent.trim() : null,
        price_text: priceEl ? priceEl.textContent.trim() : null,
        original_price_text: origEl ? origEl.textContent.trim() : null,
        rating_aria: ratingEl ? ratingEl.getAttribute('aria-label') : null,
        reviews_text: reviewsEl ? reviewsEl.textContent.trim() : null,
        brand_text: brandEl ? brandEl.textContent.trim() : null,
        availability: availEl ? availEl.textContent.trim() : null,
        images: imgs.slice(0, 6),
        bullets,
      };
    })()
""")


def _parse_price_text(text: str | None) -> float | None:
    if not text:
        return None
    cleaned = text.replace("₹", "").replace("Rs.", "").replace("INR", "").replace(",", "").strip()
    try:
        return float(cleaned.split()[0])
    except (ValueError, IndexError):
        return None


def _parse_rating(aria: str | None) -> float | None:
    # "4.2 out of 5 stars, rating details"
    if not aria:
        return None
    try:
        return float(aria.split()[0])
    except (ValueError, IndexError):
        return None


def _parse_review_count(aria: str | None) -> int | None:
    # "3,232 ratings"
    if not aria:
        return None
    try:
        return int(aria.split()[0].replace(",", ""))
    except (ValueError, IndexError):
        return None


@register_adapter
class AmazonInAdapter(EcomAdapter):
    name = "amazon.in"
    base_url = "https://www.amazon.in"
    domain_patterns = ["amazon.in"]
    supports_search = True
    supports_id_lookup = True  # ASIN
    needs_browser = True
    is_generalist = True
    description = "Amazon India — general marketplace carrying virtually every product category."

    def fetch_plan_for_search(self, query: str, limit: int = 10) -> FetchPlan:
        return FetchPlan(
            url=f"{self.base_url}/s?k={quote(query)}",
            extract_js=_SEARCH_EXTRACT_JS,
            wait_for='[data-component-type="s-search-result"]',
            hint=(
                "After javascript_tool returns the product list, call "
                f"parse_browser_search(site='{self.name}', raw=<that list>, query={query!r})."
            ),
        )

    def fetch_plan_for_details(self, url_or_id: str) -> FetchPlan:
        if url_or_id.startswith("http"):
            url = url_or_id
        else:
            # Treat as ASIN
            url = f"{self.base_url}/dp/{url_or_id}"
        return FetchPlan(
            url=url,
            extract_js=_DETAILS_EXTRACT_JS,
            wait_for="#productTitle",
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
            asin = item.get("asin")
            if not asin:
                continue
            title = item.get("title") or ""
            price_whole_str = item.get("price_whole")
            price: Price | None = None
            if price_whole_str:
                try:
                    amount = float(price_whole_str)
                except (TypeError, ValueError):
                    amount = 0.0
                if amount > 0:
                    price = Price(
                        amount=amount,
                        original=_parse_price_text(item.get("original_price_text")),
                    )

            rating: Rating | None = None
            r_val = _parse_rating(item.get("rating_aria"))
            r_cnt = _parse_review_count(item.get("reviews_aria"))
            if r_val is not None:
                rating = Rating(value=r_val, count=r_cnt or 0)

            hits.append(
                SearchHit(
                    site=self.name,
                    title=title,
                    url=f"{self.base_url}/dp/{asin}",
                    image=item.get("image"),
                    price=price,
                    rating=rating,
                    product_id=asin,
                )
            )
        return hits

    def parse_browser_product(self, raw: dict[str, Any], url: str) -> ProductDetails:
        asin = raw.get("asin") or None
        title = raw.get("title") or ""

        price: Price | None = None
        amount = _parse_price_text(raw.get("price_text"))
        if amount is not None:
            price = Price(
                amount=amount,
                original=_parse_price_text(raw.get("original_price_text")),
            )

        rating: Rating | None = None
        r_val = _parse_rating(raw.get("rating_aria"))
        r_cnt: int | None = None
        reviews_text = raw.get("reviews_text") or ""
        if reviews_text:
            import re

            m = re.search(r"([\d,]+)", reviews_text)
            if m:
                try:
                    r_cnt = int(m.group(1).replace(",", ""))
                except ValueError:
                    r_cnt = None
        if r_val is not None:
            rating = Rating(value=r_val, count=r_cnt or 0)

        availability = (raw.get("availability") or "").strip()
        availability_norm: str | None
        if not availability:
            availability_norm = None
        elif "in stock" in availability.lower():
            availability_norm = "in_stock"
        elif "unavailable" in availability.lower() or "out of stock" in availability.lower():
            availability_norm = "out_of_stock"
        else:
            availability_norm = availability

        bullets = raw.get("bullets") or []
        description = "\n".join(b for b in bullets if b) or None

        return ProductDetails(
            site=self.name,
            title=title,
            url=url,
            product_id=asin,
            description=description,
            images=raw.get("images") or [],
            price=price,
            rating=rating,
            seller=(raw.get("brand_text") or None),
            availability=availability_norm,
        )
