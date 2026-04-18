# TODO: IKEA India — search URL is /in/en/search/?q=<query>. Product pages use
# /in/en/p/<slug>-<article-number>/. IKEA exposes an internal search JSON API
# (visible in network tab, under sik.search.blue.cdtapps.com or similar). JSON-LD
# is present on PDPs. Cloudflare-ish protection on some routes.

from ..base import EcomAdapter
from ..errors import NotImplementedAdapterError
from ..models import ProductDetails, SearchHit
from ..registry import register_adapter


@register_adapter
class IkeaInAdapter(EcomAdapter):
    name = "ikea.com/in"
    base_url = "https://www.ikea.com/in/en"
    domain_patterns = ["ikea.com/in", "ikea.com"]
    supports_search = True
    supports_id_lookup = False
    description = "IKEA India — furniture, home furnishings, kitchen, lighting, storage."
    categories = ["furniture", "home_decor", "kitchen", "lighting", "storage"]

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        raise NotImplementedAdapterError("ikea.com/in search pending")

    async def get_details(self, url_or_id: str) -> ProductDetails:
        raise NotImplementedAdapterError("ikea.com/in details pending")
