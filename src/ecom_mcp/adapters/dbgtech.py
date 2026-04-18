from ..registry import register_adapter
from ._shopify import ShopifyAdapter


@register_adapter
class DbgTechAdapter(ShopifyAdapter):
    name = "dbgtechstore.in"
    base_url = "https://dbgtechstore.in"
    domain_patterns = ["dbgtechstore.in"]
    supports_search = True
    supports_id_lookup = False
    description = (
        "DBG Tech Store — Indian tech accessories retailer (cables, chargers, small electronics)."
    )
    categories = ["electronics", "accessories", "gadgets"]
