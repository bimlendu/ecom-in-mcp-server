# TODO: Implement Flipkart scraping. Search endpoint is /search?q=<query>.
# Product URLs look like /<slug>/p/<pid>?pid=<FSN>. FSN is Flipkart's stable SKU.
# Pages are React-rendered but embed structured data in __INITIAL_STATE__ / JSON-LD.
# Moderate-to-heavy bot detection — may need header tuning or Playwright fallback.

from ..base import EcomAdapter
from ..errors import NotImplementedAdapterError
from ..models import ProductDetails, SearchHit
from ..registry import register_adapter


@register_adapter
class FlipkartAdapter(EcomAdapter):
    name = "flipkart.com"
    base_url = "https://www.flipkart.com"
    domain_patterns = ["flipkart.com"]
    supports_search = True
    supports_id_lookup = False
    is_generalist = True
    description = (
        "Flipkart — general Indian marketplace: electronics, fashion, home, books, groceries."
    )

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        raise NotImplementedAdapterError("flipkart.com search pending")

    async def get_details(self, url_or_id: str) -> ProductDetails:
        raise NotImplementedAdapterError("flipkart.com details pending")
