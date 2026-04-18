# TODO: dbgtechstore.in — try Shopify endpoints first. If /search/suggest.json or
# /products.json returns data, this is a straight port of ModoAdapter. If not,
# fall back to HTML scraping with selectolax on /search?q=<query>.

from ..base import EcomAdapter
from ..errors import NotImplementedAdapterError
from ..models import ProductDetails, SearchHit
from ..registry import register_adapter


@register_adapter
class DbgTechAdapter(EcomAdapter):
    name = "dbgtechstore.in"
    base_url = "https://dbgtechstore.in"
    domain_patterns = ["dbgtechstore.in"]
    supports_search = True
    supports_id_lookup = False
    description = (
        "DBG Tech Store — Indian tech accessories retailer (cables, chargers, small electronics)."
    )
    categories = ["electronics", "accessories", "gadgets"]

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        raise NotImplementedAdapterError("dbgtechstore.in search pending")

    async def get_details(self, url_or_id: str) -> ProductDetails:
        raise NotImplementedAdapterError("dbgtechstore.in details pending")
