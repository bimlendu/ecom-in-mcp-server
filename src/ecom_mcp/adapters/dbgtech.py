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
        "DBG Tech Store — Indian tech accessories retailer (cables, chargers, small electronics). "
        "Also carries Aqara smart-home gear via the same distributor network as in.modo.store."
    )
    categories = ["electronics", "accessories", "gadgets", "smart_home"]
