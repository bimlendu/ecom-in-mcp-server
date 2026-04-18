import httpx
import pytest
import respx

from ecom_mcp.adapters.urbanladder import UrbanLadderAdapter
from ecom_mcp.cache import cache

PDP_HTML = """<!doctype html>
<html><head>
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Suzy Coffee Table",
  "sku": "UL-SUZY-001",
  "description": "Compact coffee table",
  "image": ["https://cdn.example/img1.jpg", "https://cdn.example/img2.jpg"],
  "brand": {"@type": "Brand", "name": "Urban Ladder"},
  "offers": {
    "@type": "Offer",
    "price": "12990.00",
    "priceCurrency": "INR"
  },
  "aggregateRating": {
    "@type": "AggregateRating",
    "ratingValue": "4.3",
    "reviewCount": "128"
  }
}
</script>
</head><body></body></html>
"""


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    cache.clear()


@respx.mock
async def test_get_details_parses_jsonld() -> None:
    respx.get("https://www.urbanladder.com/products/suzy-coffee-table").mock(
        return_value=httpx.Response(200, text=PDP_HTML)
    )

    d = await UrbanLadderAdapter().get_details(
        "https://www.urbanladder.com/products/suzy-coffee-table"
    )
    assert d.title == "Suzy Coffee Table"
    assert d.product_id == "UL-SUZY-001"
    assert d.price is not None
    assert d.price.amount == 12990.0
    assert d.price.currency == "INR"
    assert d.rating is not None
    assert d.rating.value == 4.3
    assert d.rating.count == 128
    assert d.seller == "Urban Ladder"
    assert len(d.images) == 2


@respx.mock
async def test_blocked_status_raises() -> None:
    from ecom_mcp.errors import BlockedError

    respx.get("https://www.urbanladder.com/products").mock(return_value=httpx.Response(403))
    with pytest.raises(BlockedError):
        await UrbanLadderAdapter().search("sofa")
