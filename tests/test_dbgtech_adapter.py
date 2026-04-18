import httpx
import pytest
import respx

from ecom_mcp.adapters.dbgtech import DbgTechAdapter
from ecom_mcp.cache import cache


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    cache.clear()


@respx.mock
async def test_dbgtech_search_parses_shopify_suggest_json() -> None:
    respx.get("https://dbgtechstore.in/search/suggest.json").mock(
        return_value=httpx.Response(
            200,
            json={
                "resources": {
                    "results": {
                        "products": [
                            {
                                "id": 9999,
                                "title": "USB-C Charger 65W",
                                "url": "/products/usb-c-charger-65w",
                                "image": "https://cdn.example/c.jpg",
                                "price": "₹2,499.00",
                            }
                        ]
                    }
                }
            },
        )
    )
    hits = await DbgTechAdapter().search("charger", limit=5)
    assert len(hits) == 1
    assert hits[0].site == "dbgtechstore.in"
    assert hits[0].url == "https://dbgtechstore.in/products/usb-c-charger-65w"
    assert hits[0].price is not None
    assert hits[0].price.amount == 2499.0
