# Moglix is an Angular SSR app that does NOT pre-render product search results —
# the ssr-pwa-state <script> blob always comes back with empty `products` and
# `inputSearchString: "unrefined"`. Product data is fetched client-side after
# hydration, so pure HTTP scraping yields nothing.
#
# Implementation paths when we tackle this:
#   1. Playwright fallback (execute JS, wait for product cards)
#   2. Reverse-engineer the XHR endpoint (watch network tab; may require cookies
#      or specific headers). Fragile.
#
# Until then, this adapter stays a stub so that `search_products` truthfully
# reports `not_implemented` rather than returning misleading empty results.

from ..base import EcomAdapter
from ..errors import NotImplementedAdapterError
from ..models import ProductDetails, SearchHit
from ..registry import register_adapter


@register_adapter
class MoglixAdapter(EcomAdapter):
    name = "moglix.com"
    base_url = "https://www.moglix.com"
    domain_patterns = ["moglix.com"]
    supports_search = True
    supports_id_lookup = False
    description = "Moglix — B2B marketplace for industrial supplies, tools, MRO, and construction."
    categories = ["industrial", "tools", "electrical", "safety", "mro", "hardware"]

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        raise NotImplementedAdapterError("moglix.com requires JS execution (Playwright) — pending")

    async def get_details(self, url_or_id: str) -> ProductDetails:
        raise NotImplementedAdapterError("moglix.com requires JS execution (Playwright) — pending")
