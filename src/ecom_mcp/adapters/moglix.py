# TODO: Implement Moglix scraping. B2B marketplace, lighter bot protection.
# Search: /search/<query-slug>. Product: /<slug>/MP<numeric-id>. Check for a
# /api/search endpoint in the network tab — often returns clean JSON.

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
        raise NotImplementedAdapterError("moglix.com search pending")

    async def get_details(self, url_or_id: str) -> ProductDetails:
        raise NotImplementedAdapterError("moglix.com details pending")
