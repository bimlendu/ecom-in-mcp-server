# TODO: Implement Amazon.in scraping. Expect heavy bot detection (CAPTCHA,
# interstitials). Approach: start with /dp/<ASIN> endpoint for details (stable URL
# shape), then /s?k=<query> for search. Likely needs Playwright fallback for
# reliability — keep headers realistic and be prepared for 503/HTML dog pages.

from ..base import EcomAdapter
from ..errors import NotImplementedAdapterError
from ..models import ProductDetails, SearchHit
from ..registry import register_adapter


@register_adapter
class AmazonInAdapter(EcomAdapter):
    name = "amazon.in"
    base_url = "https://www.amazon.in"
    domain_patterns = ["amazon.in"]
    supports_search = True
    supports_id_lookup = True  # ASIN
    is_generalist = True
    description = "Amazon India — general marketplace carrying virtually every product category."

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        raise NotImplementedAdapterError("amazon.in search pending")

    async def get_details(self, url_or_id: str) -> ProductDetails:
        raise NotImplementedAdapterError("amazon.in details pending")
