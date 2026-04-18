from ..registry import register_adapter
from ._shopify import ShopifyAdapter


@register_adapter
class ModoAdapter(ShopifyAdapter):
    name = "in.modo.store"
    base_url = "https://in.modo.store"
    domain_patterns = ["in.modo.store"]
    supports_search = True
    supports_id_lookup = False
    description = (
        "Aqara India (via Modo) — smart-home hubs, sensors, switches, cameras, automation."
    )
    categories = ["smart_home", "iot", "home_automation"]
