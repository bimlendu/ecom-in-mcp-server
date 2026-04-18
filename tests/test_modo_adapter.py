import httpx
import pytest
import respx

from ecom_mcp.adapters.modo import ModoAdapter
from ecom_mcp.cache import cache


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    cache.clear()


@respx.mock
async def test_search_parses_shopify_suggest_json() -> None:
    respx.get("https://in.modo.store/search/suggest.json").mock(
        return_value=httpx.Response(
            200,
            json={
                "resources": {
                    "results": {
                        "products": [
                            {
                                "id": 1234,
                                "title": "Modo Pro Mouse",
                                "url": "/products/modo-pro-mouse",
                                "image": "https://cdn.example/img.jpg",
                                "price": "Rs. 1,299.00",
                            }
                        ]
                    }
                }
            },
        )
    )

    hits = await ModoAdapter().search("mouse", limit=5)
    assert len(hits) == 1
    hit = hits[0]
    assert hit.site == "in.modo.store"
    assert hit.title == "Modo Pro Mouse"
    assert hit.url == "https://in.modo.store/products/modo-pro-mouse"
    assert hit.price is not None
    assert hit.price.amount == 1299.0
    assert hit.product_id == "1234"


@respx.mock
async def test_get_details_parses_shopify_product_json() -> None:
    respx.get("https://in.modo.store/products/modo-pro-mouse.json").mock(
        return_value=httpx.Response(
            200,
            json={
                "product": {
                    "id": 1234,
                    "title": "Modo Pro Mouse",
                    "vendor": "Modo",
                    "body_html": "<p>great mouse</p>",
                    "images": [{"src": "https://cdn.example/img.jpg"}],
                    "variants": [
                        {
                            "price": "1299.00",
                            "compare_at_price": "1799.00",
                            "available": True,
                        }
                    ],
                }
            },
        )
    )

    d = await ModoAdapter().get_details("https://in.modo.store/products/modo-pro-mouse")
    assert d.title == "Modo Pro Mouse"
    assert d.seller == "Modo"
    assert d.price is not None
    assert d.price.amount == 1299.0
    assert d.price.original == 1799.0
    assert d.availability == "in_stock"
    assert d.images == ["https://cdn.example/img.jpg"]
